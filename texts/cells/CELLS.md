# Cells, layers P0 and A: witness and verse cells for the texts on disk

Made by `tools/build_cells.py` in run P0 (2026-11-09) and extended in run A (2026-11-09: the SBLGNT and apparatus witnesses now cover all 27 New Testament books, and a changed witness is recorded in the ledger as a spend and a produce), following PROTOCOL.md sections 2 to 5. This file states exactly how every id and root is computed, so anyone with the same public texts can recompute all of them without trusting us. If this file and the code ever disagree, that is a bug; the code is what produced the cells.

Commands, run from the `gospels` folder:
- `python tools/build_cells.py --reason "TEXT"` builds every file below from the texts. If a witness's id changed, it appends the ledger lines of section 8 with that reason; without `--reason` it then stops with exit 2 and writes nothing. When no witness changed, `--reason` is not needed and the ledger is left alone.
- `python tools/build_cells.py --verify` recomputes everything from the texts, compares with the cell files and replays the ledger (section 8). Exit 0 on match, 1 on mismatch (it names the file, and the changed or new text file or the first differing addresses).
- `python tools/build_cells.py --report` prints the count checks (BSB against books.json, SBLGNT addresses against BSB addresses, SBLGNT verse cells per book).
- Any input with an unexpected shape (BOM, blank line, bad reference, duplicate address) stops the build with exit 2. It never guesses.

## 1. File layout (texts/cells/)

| File | What |
|---|---|
| `verses-bsb.jsonl` | 31,102 verse cells, witness `bsb`, all 66 books, canonical order |
| `verses-sblgnt.jsonl` | 7,939 verse cells, witness `sblgnt`, the 27 New Testament books, canonical order (3,768 at P0: the four Gospels) |
| `witness-bsb.json` | the BSB witness cell |
| `witness-sblgnt.json` | the SBLGNT witness cell |
| `witness-sblgnt-apparatus.json` | the SBLGNT apparatus witness cell (since run D2 it carries `variant_count` and `root`) |
| `variants-sblgnt.jsonl` | 6,934 variant cells, one per apparatus unit, the 27 New Testament books, canonical order (run D2; section 11) |
| `ledger.jsonl` | the append-only ledger for this store |
| `spent/<id>.json` | each spent witness cell, the exact bytes of the witness file it replaced (run A: the P0 sblgnt and sblgnt-apparatus witnesses; run D2: the run A apparatus witness) |
| `P0-progress.md`, `P0-baseline.sha256`, `P0-check-quotes-before.txt` | the P0 run's working notes; not cells |

Run A's working notes are outside this folder: `texts/A-progress.md` and `texts/A-baseline/`.

Every file is UTF-8 without a byte order mark, with LF line ends and a final LF.
- A `.jsonl` file holds one cell per line, and each line is the canonical JSON (section 2) of the whole cell, `id` included.
- A witness `.json` file holds the whole cell, `id` included, as Python `json.dumps(cell, sort_keys=True, indent=2, ensure_ascii=False)` plus a final LF. That layout is for reading only. The id is always computed from canonical JSON.

## 2. Canonical JSON

Canonical JSON is Python `json.dumps(obj, sort_keys=True, separators=(",", ":"), ensure_ascii=False)`, encoded as UTF-8:
- keys sorted by code point (all keys here are ASCII);
- no spaces between tokens;
- non-ASCII characters written as themselves, not as `\u` escapes;
- `true` and `false` for booleans.

At P0, and still after run A, no verse text or witness field contains a straight double quote, a backslash or a control character, so no cell needs any JSON escape (measured: the cell files contain no backslash). If a later field does, Python's escapes apply (`\"`, `\\`, `\n`, `\r`, `\t`, `\b`, `\f`, other control characters as `\u00xx` with lowercase hex).

## 3. The id rule

`id` = the SHA-256 of the UTF-8 bytes of the canonical JSON of the cell with its `id` field removed, written as 64 lowercase hex digits. The same rule gives the id of both kinds made at P0 (verse and witness), and later kinds should keep it. Ledger lines are not cells and have no id.

Test vector. The cell for Genesis 1:1 without its id has these canonical bytes:

```
{"address":"Gen.1.1","empty":false,"kind":"verse","text":"In the beginning God created the heavens and the earth.","witness":"bsb"}
```

Their SHA-256, and so the id, is `d7eecbd1e6fc42004e68813bdafa249e139292d3b52c0486c02eebc01dc0ff55`.

## 4. The normalization rule (verse text and SBLGNT titles)

Starting from the bytes of a text file:
1. Decode as UTF-8. A byte order mark at the start is an error.
2. Split at LF (U+000A). If the file ends in LF, the empty piece after the last LF is dropped. Any other blank line is an error.
3. Split a verse line at its first TAB (U+0009). The part before is the reference and the part after is the raw text.
4. Text = Unicode NFC of the raw text, then remove every trailing character in the set {U+0020 SPACE, U+0009 TAB, U+000D CARRIAGE RETURN}. The CR is the first half of a CRLF line end. Nothing else is changed: inner spaces, punctuation, case and the SBLGNT sigla (`⸀ ⸂ ⸃ ⸄ ⸅ ⟦ ⟧`) all stay as they are. If the result still ends in any other whitespace character, the build stops (none does).

Measured at P0, this is everything the rule changes relative to the file bytes:
- every BSB line loses its CR;
- every SBLGNT verse line loses one trailing space;
- 8 SBLGNT verses change under NFC: U+037E GREEK QUESTION MARK becomes U+003B SEMICOLON, its canonical equivalent. They are Matt.12.3, Matt.13.55, Mark.7.19, Mark.14.60, Luke.6.3, Luke.12.49, John.4.27, John.14.5. All other SBLGNT question marks are already U+003B in the file. Anyone comparing a quotation with the raw file bytes instead of with the cell text sees a difference in these 8 verses.
- No BSB text changes under NFC.

Measured at run A on the 23 books it added (4,171 verse lines):
- every verse line loses one trailing space;
- 19 verses change under NFC. In 17, U+037E GREEK QUESTION MARK becomes U+003B SEMICOLON: Rom.2.23, Rom.6.21, Rom.13.3, 1Cor.5.13, 1Cor.6.19, 1Cor.7.18, 1Cor.7.21, 1Cor.7.27, 2Cor.12.19, Gal.3.3, Jas.2.1, Jas.2.19, Jas.4.5, Jas.5.6, Jas.5.13, Jas.5.14, Rev.15.4. In 2, U+0387 GREEK ANO TELEIA becomes U+00B7 MIDDLE DOT, its canonical equivalent: Acts.3.25 and Jas.2.11 (3 occurrences; everywhere else the files already use U+00B7, 4,255 times). This second kind does not occur in the Gospels.
- So in the 27 books, 27 verse cells differ from the file bytes by more than the trailing space: 25 by the question mark, 2 by the raised dot.

## 5. Verse cells

| Field | Value |
|---|---|
| `kind` | `"verse"` |
| `witness` | the witness key: `"bsb"` or `"sblgnt"` |
| `address` | `<book id>.<chapter>.<verse>`, e.g. `Matt.6.9` |
| `text` | the verse text by the normalization rule |
| `empty` | `true` exactly when `text` is the empty string |
| `id` | by the id rule |

Notes:
- `witness` holds the witness key, not the witness cell's id. The witness id depends on the root over the verse ids, so putting it inside the verse cells would be circular.
- In `address`, the book id comes from `texts/books.json`. Chapter and verse are decimal integers without leading zeros, in the English numbering printed in the file.
- BSB input: for each book in books.json, the file named by its `file` field. Every line must be `<bsb_label> <chapter>:<verse><TAB><text>`, with `bsb_label` from books.json; anything else stops the build. The 16 verses the BSB prints with empty text get cells with `"text":""` and `"empty":true`.
- SBLGNT input: for each book whose `greek` field is not null, that file (since run A, all 27 New Testament books). Line 1 is the title line (no TAB); it is not a verse and is recorded in the witness cell. Every other line must be `<book id> <chapter>:<verse><TAB><text>`.
- Canonical order: book `order` from books.json, then chapter, then verse, compared as integers. The files on disk are already in this order.
- A duplicate address within one witness stops the build.

## 6. Witness cells

| Field | Value |
|---|---|
| `kind` | `"witness"` |
| `witness` | the key: `"bsb"`, `"sblgnt"` or `"sblgnt-apparatus"`; verse cells name their witness by this key |
| `name`, `license`, `source`, `fetch_date` | copied from `texts/README.md`; `"unknown"` where the README says nothing. Since run A the sblgnt and sblgnt-apparatus `fetch_date` names two dates, one per batch of files: `2026-11-04 (Matt, Mark, Luke, John); 2026-11-09 (the other 23 books)` |
| `fetch_note`, `source_note` | present where there is something checkable to add about the date or the source (run A: the clone and its commit; the unrecorded source of the four Gospel apparatus files) |
| `attribution` | sblgnt and sblgnt-apparatus only (since run A): the attribution line from `texts/README.md`, which CC BY 4.0 requires to travel with the text |
| `files` | object: path relative to `texts/` maps to the lowercase hex SHA-256 of the file's bytes |
| `verse_count`, `root` | bsb and sblgnt: the number of verse cells and their Merkle root (section 7). The sblgnt-apparatus witness has no `verse_count`; since run D2 it has `variant_count` and a `root` over its variant cells by the same rule (section 11) |
| `titles` | sblgnt only: book id maps to the title line, by the normalization rule |
| `id` | by the id rule; it covers every field above, root included, so the witness id commits to every verse cell |

`files` for each witness:
- bsb: the 66 book files named in books.json `file`, plus `bsb/bsb-full.txt`, the download they were cut from.
- sblgnt: the paths in books.json `greek`.
- sblgnt-apparatus: the paths in books.json `apparatus`.

The apparatus witness has no `verse_count` and no `root`; its units become variant cells in a later run.

## 7. The root rule

1. Leaves: the ids of the witness's verse cells in canonical order, each as its 32 raw bytes (the hex decoded).
2. While more than one node remains: if the count is odd, pair the last node with itself (append a copy of it). Then replace each pair, left to right, by SHA-256(left || right), where `||` joins the two 32-byte values into 64 bytes.
3. The root is the one remaining node, written as 64 lowercase hex digits. One leaf: the root is that leaf. No leaves: undefined, and the build stops.

Known limit: because an odd node is paired with itself, a list ending in `c` and the same list with an extra `c` can share a root. The witness cell closes this: its `verse_count` is covered by its id, and a duplicate address stops the build.

## 8. The ledger

`ledger.jsonl` holds one canonical JSON object per line and is append-only. The P0 genesis is one line per witness cell, in the order bsb, sblgnt, sblgnt-apparatus:

```
{"cell":"<witness id>","op":"produce","reason":"P0 genesis"}
```

Every line has exactly the keys `op` (`produce` or `spend`), `cell` (a witness id) and `reason`. Producing a witness cell produces its verse cells as a set: they are committed by the witness's root and are not listed one by one.

Changes (since run A). A build replays the ledger and compares the live set with the recomputed witnesses. For each witness, in the order bsb, sblgnt, sblgnt-apparatus, whose recomputed id is not live, it appends two lines:

```
{"cell":"<old witness id>","op":"spend","reason":"<reason>"}
{"cell":"<new witness id>","op":"produce","reason":"<reason>"}
```

- The old id is the id of the witness file then on disk, which must hash to its own id and be live; otherwise the build stops (exit 2), since it cannot tell which cell the new one replaces. A witness with no file yet gets only the produce line.
- The reason comes from `--reason`; run A's is `run A: 23 books added`.
- The old witness file is kept byte for byte as `spent/<old id>.json`, so the spent cell can still be read and rehashed.
- Write order: the spent copy, then the ledger, then the cell files, so a build cut off midway can be rerun.
- Earlier lines are never rewritten. A build with nothing changed leaves the ledger byte-identical.
- Verse cells a new witness shares with a spent one (run A: all 3,768 Gospel verse cells, byte for byte the same lines) are neither spent nor produced again; they belong to both witnesses' sets.

Replay rules: reading the lines in order, `produce` adds the cell to the live set and `spend` removes it. A cell produced twice, or spent while not live, stops the build. After the replay the live set must be exactly the recomputed witness cells. The build makes the same shape, genesis and replay checks before it appends anything, and stops with exit 2 if one fails.

`--verify` checks: every line has the shape above and is in canonical JSON; the first three lines are the P0 genesis lines (the P0 ids of section 9, also written in the code); the replay is valid; the live set equals the recomputed witnesses; every spent cell has its copy in `spent/`, and the copy hashes to its name.

## 9. Values at P0 (2026-11-09)

| Witness | verse_count | root | witness id |
|---|---|---|---|
| bsb | 31,102 | `f5042e936e459f2ba459a2fd756ad73a03ec26c8e1008cbce15dc6503c638dec` | `f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945` |
| sblgnt | 3,768 | `2f3f39caaa5cce43c6f5687ee57d83123cf83056c781d02225ce124bf93566ed` | `3ec3310f4f79d5dbdc7eb7c6df7b56d638f41520e1b57019273f519c9b8e0085` |
| sblgnt-apparatus | none | none | `316a4498794d13a628ff9f19ee220b479d5694ded85ad7684149ff69e0c2fb04` |

## 9a. Values after run A (2026-11-09)

| Witness | verse_count | root | witness id |
|---|---|---|---|
| bsb (unchanged) | 31,102 | `f5042e936e459f2ba459a2fd756ad73a03ec26c8e1008cbce15dc6503c638dec` | `f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945` |
| sblgnt | 7,939 | `b5b05211e58355a6ce90140dd37d7d6ea78da2b7bcc9dfbf6766c7b3bdd52a84` | `470d1bc72f6bf1850d5a77a055f903486aadb9d56fdc54fbfd5409aca9e4c206` |
| sblgnt-apparatus | none | none | `997ab277af97c0888a6e1d7366e9ac6bde972881d6ce92873108d777367c3a80` |

The ledger has 7 lines: the 3 of P0, then spend `3ec3310f...`, produce `470d1bc7...`, spend `316a4498...`, produce `997ab277...`, each with the reason `run A: 23 books added`. The two P0 witnesses that were spent are in `spent/`. The spent sblgnt root (`2f3f39ca...`) still recomputes from the first 3,768 lines of `verses-sblgnt.jsonl`, which are the P0 Gospel cells unchanged, and the four files it names still have their hashes.

What these prove: as of the last passing `--verify`, the cells match these file bytes under these rules. That rests on sha256 having no practical collisions, the same assumption git and most content-addressed stores make.

What they do not prove:
- That a file is a faithful copy of its edition upstream. Recording the upstream commit hash, or the hash of the original download, would close this gap. Run A closed part of it for the Greek: all 54 SBLGNT text and apparatus files on disk, the four Gospel books included, equal the git blobs of upstream commit d7f35adca9ec410e1d1499c63b4dd989d76c8d4d in the clone (the apparatus once its CRLF line ends are turned back into LF); the check is `texts/A-baseline/scripts/measure.py`. Still open: that this commit is what LogosBible published (it came by a shallow clone from GitHub and was not checked further), and the BSB download.
- Anything about how a verse should be read. Even the text step makes two small choices, both written down above: NFC turns the Greek question mark into a plain semicolon (8 Gospel verses; 25 in the 27 books) and the Greek ano teleia into a middle dot (2 verses, Acts.3.25 and Jas.2.11), and trailing spaces are stripped. Run D's quotation check must make the same two choices, or a quotation typed with the Greek question mark or the ano teleia would fail to match its own verse.

What this makes possible: anyone holding the same public files can recompute every id and root. If they also hold a copy of the roots recorded before a change (the table above today; anchored releases later, PROTOCOL.md section 7), they can catch a silent change to any single verse without trusting whoever built the cells.

## 10. Run D: the locator and the in-verse check

In one line: the check finds the verses where each quotation's words stand, and says whether a reference near the quotation points there.

Made by run D (2026-11-09): `tools/locate.py` and two opt-in modes of `tools/check_quotes.py`, `--locate` and `--index`. Without a `--` flag the checker's output is unchanged, byte for byte. The full rules are in `python -B tools/check_quotes.py --help`; this section states what is needed to recompute the results. Run D's working notes: `texts/D-progress.md` and `texts/D-baseline/`.

Matching (tools/locate.py):
- Quotations: exactly the ones line 1 of the checker counts (its pattern, three or more words).
- Normalization: Unicode NFC of the quotation, then the checker's own `norm()` (curly double and single quotes made straight, each run of whitespace made one space, ends stripped). Verse texts get `norm()` too; they are NFC already (section 4), so a quotation typed with U+037E or U+0387 matches its cell. The SBLGNT sigla are not removed: a Greek quotation matches only with the same sigla as the cell.
- Witness: a quotation containing a Greek letter is searched in the SBLGNT cells, any other in the BSB cells.
- Span: within a book, the verse texts are joined in canonical order with one space between verses. So a quotation can run from one verse into the next, across a chapter boundary too. Books are kept apart: no match runs from the end of one book into the next.
- Match: a plain substring match, as in the checker. Every occurrence is kept, overlapping ones too.

References. Both kinds come from the checker's line 2 patterns, not new ones:
- book-named references, as line 2 resolves them;
- bare chapter:verse strings, as line 2 counts them (its BARE pattern, outside its runs), with line 2's range ending read after them (13:29-30). A bare reference names no book, so it is compared on chapter and verse only, in whichever book the quotation was found: it proves the verse number, not the book. The counts say how many IN-CITED rest on a bare reference alone. A bare string followed by a colon ("BSB 3:13:") is not one, as in line 2.

Near. A line of the file is the unit: in these documents a paragraph, a list item, a table row and a heading are each one line.
- `line` (shipped default): every reference on the line or lines the quotation occupies.
- `nearest` (`--near=nearest`): on those lines, the last run of references that ends before the quotation, the first run that starts after it, and any run inside it. A run is a reference and the references that continue it (Matthew 3:2; 4:17; 10:7); bare ones joined by "," or ";" also make one run.

Verdicts: IN-CITED (an occurrence lies wholly inside a nearby reference or range: from its first to its last verse, and in the same book for a named reference); ELSEWHERE (found, but no occurrence inside any nearby reference); NO-REF (found, no reference near); NOT-FOUND (not in the witness searched).

Why `line`. Counts on the 15 Markdown files of theme 1 (9,691 quotations), bare references counted:

| near | IN-CITED | ELSEWHERE | NO-REF | NOT-FOUND |
|---|---|---|---|---|
| line (shipped) | 3,838 | 636 | 223 | 4,994 |
| nearest | 3,706 | 768 | 223 | 4,994 |

On KINGDOM-OF-GOD.md alone (273 quotations): line 224, 36, 13, 0; nearest 219, 41, 13, 0. NO-REF is the same under both by construction, so the choice moves quotations only between IN-CITED and ELSEWHERE (132 over the 15 files, 5 in KINGDOM-OF-GOD.md). Run D read each of the 22 moves on a quotation of six or more words. In every one, the same paragraph cites the verse that holds the words, only further from the quotation. None was a wrong reference next to the quotation hidden by a right one elsewhere in the paragraph. The cost of `line`: in a long paragraph a short common phrase ("the kingdom of God", 63 verses) can be credited to any reference in it. `nearest` stays available for a stricter reading.

Sensitivity to the other two choices:
- Book-named references only (no bare ones): line 1,621, 979, 2,097, 4,994; nearest 1,567, 1,033, 2,097, 4,994; KINGDOM-OF-GOD.md line 136, 118, 19, 0. The difference is the documents' habit of naming the book in prose and citing the verse bare (Matthew adds "..." (10:23)).
- Overlap instead of containment: 3 verdicts change in the 15 files, all two-verse quotations cited by their first verse, all in 02-reading-second-temple.md.
- Removing the SBLGNT sigla from both sides would find 1 more Greek quotation (01-text-matt.md, Luke 16:16). Not done: the normalization stays the one written above.

`index.json` (one per theme folder, made by `check_quotes.py --index <folder>`, never edited by hand):
- Keys: `kind` ("index"), `theme`, `near`, `made_by`, `witnesses` (witness key to witness id, as in section 9a), `cells` (witness key, then verse address, to verse cell id, for every address in any occurrence), `documents`, `id`.
- `documents`: one entry per `.md` file directly in the folder, sorted by name: `file`, `sha256` of its bytes, `counts` (per verdict, plus how many IN-CITED rest on a bare reference alone), `references`, `quotations`.
- `references`, in document order: `{"ref", "line", "from", "to", "resolves"}` for a book-named one, `{"ref", "line", "bare": true}` for a bare one.
- `quotations`, in document order: `line`, `text` (normalized), `witness` (the one searched), `verdict`, `near` (positions in `references`, counted from 0) and `found` (each occurrence as the list of the verse addresses it covers, first to last; `cells` gives their ids).
- `id`: the section 3 rule over the whole object without `id`. The file is UTF-8, LF, with a final LF, keys sorted, laid out one reference, quotation or cell per line for reading; the id is computed from canonical JSON, not from that layout.
- `--index --verify <folder>` recomputes and compares bytes: exit 0 on a match, 1 on a mismatch (naming each document whose bytes or results changed, or a changed witness), 2 on bad arguments. Any edit to any `.md` file in the folder, STATUS.md included, makes it report a mismatch until the index is rebuilt.
- The index is a generated view, not a ledger cell: nothing is produced or spent in `ledger.jsonl` for it.

What the check does not prove:
- that a quotation is read rightly;
- that a bare reference means the book the quotation was found in;
- anything about a quotation of a variant reading: the BSB does not print it at the cited verse, so it shows as ELSEWHERE or NOT-FOUND;
- a quotation with an ellipsis or in paraphrase: it shows as NOT-FOUND;
- word boundaries: "he kingdom" matches inside "the kingdom", as in the checker.

Values at run D (2026-11-09): theme 1 `index.json` 3,190,943 bytes, sha256 `bfa86bf1e26bce0e14182eb9794edd414b356fd3f4d35279985fbbbd37867ba9`, id `5ab3a7bf44551088...`; two builds byte-identical; `--verify` match.

## 11. Run D2: variant cells (the SBLGNT apparatus)

In one line: each of the 6,934 units in the 27 apparatus files on disk is now a cell, named by its hash, at the verse address where the apparatus prints it.

Made by run D2 (2026-11-09) in `tools/build_cells.py`; working notes in `texts/D2-progress.md` and `texts/D2-baseline/`. Two older statements in this file are now out of date, and this section replaces them. Section 6 says the apparatus witness has no `verse_count` and no `root`; it now has `variant_count` and `root`. The file table in section 1 does not list the new file, `variants-sblgnt.jsonl`.

File: `variants-sblgnt.jsonl`, 6,934 variant cells, one per apparatus unit in the 27 New Testament books, laid out like the other `.jsonl` files (section 1). Order: book `order` from books.json, then chapter, then verse, then `unit`. No field needs a JSON escape (measured: the file contains no backslash).

Reading an apparatus file (`sblgnt-apparatus/<id>.txt`, the books.json `apparatus` path):
1. UTF-8 without BOM, split at LF, the empty piece after the last LF dropped, one CR at the end of each line removed (the files have CRLF). A CR anywhere else stops the build.
2. Line 1 is a Greek title line, line 2 is blank.
3. Then blocks: a header `<bsb_label> <chapter>:<verse>` (`Matthew 6:13`, `1 Corinthians 1:1`, `Jude 1:5`), one line per unit, then a blank line or the end of the file. Headers strictly increase within a file. A header with no unit, a repeated header, two blank lines in a row, or a line of only whitespace stops the build.

These are the blocks the `apparatus` command of `tools/verse.py` reads (the header, then every line up to the next blank line). Measured at D2: the two agree on every unit (the checks below).

How a unit maps to a verse address. `address` is the header's book id, chapter and verse, in the verse cell form (`Matt.6.13`). Every unit of a block gets the header's address, and `unit` is its place in the block, from 1. The cell stays at the header's address even when the unit reports text with other verse numbers:
- a range in the first unit's verse number: `Luke.22.43` unit 1 is marked 43 to 44 and covers both verses;
- a reading that adds verses the SBLGNT does not print, numbered inside the reading: Matt 17:21 at `Matt.17.20` unit 4, Acts 8:37 at `Acts.8.36`, the doxology of Romans 16:25 to 27 at `Rom.16.24` unit 2 and at `Rom.14.23`, John 7:53 to 8:11 at `John.7.52` unit 2.

Two fields say whether a verse cell exists at the address: `verse_in_sblgnt` and `verse_in_bsb`. No unit is ever dropped. Measured at D2: all 4,468 addresses have an SBLGNT verse cell, so `verse_in_sblgnt` is true in every cell; `verse_in_bsb` is false only at `Rev.12.18` (1 unit), a verse number the BSB lacks (texts/README.md).

| Field | Value |
|---|---|
| `kind` | `"variant"` |
| `witness` | `"sblgnt-apparatus"` (the key, not the witness id, as for verse cells) |
| `address` | as above |
| `unit` | the place of the unit within its block, from 1 |
| `marker` | the first token of the line as printed: for unit 1 the verse number (`13`, `1:5` at a new chapter, or a range such as `43` U+2013 `44`); for every later unit the bullet U+2022 |
| `raw` | the whole line in NFC, with only its line end removed |
| `sblgnt_reading` | the reading left of the `]`, which is the SBLGNT's own text: `{"text", "witnesses"}` |
| `other_readings` | the readings right of the `]`, in printed order, each `{"text", "witnesses"}` |
| `regular` | `true` when the split below accounts for the whole line |
| `verse_in_sblgnt`, `verse_in_bsb` | `true` when that witness has a verse cell at `address` |
| `id` | by the id rule (section 3) |

`raw`. Unlike verse text (section 4), trailing spaces are kept: `raw` is the line exactly, after NFC. 2,504 units end in whitespace: 2,503 in a space and one (`Mark.3.17` unit 1) in U+00A0 NO-BREAK SPACE, which the verse rule would stop on. NFC changes 75 unit lines: 25 times U+0387 GREEK ANO TELEIA becomes U+00B7 MIDDLE DOT, and 79 times a Greek vowel with oxia (U+1F71, U+1F73, U+1F75, U+1F77, U+1F79, U+1F7B, U+1F7D) becomes its canonical equivalent with tonos (U+03AC, U+03AD, U+03AE, U+03AF, U+03CC, U+03CD, U+03CE). The apparatus has no U+037E. NFC is what makes a reading comparable with the text of the verse cells.

The split, from `raw`:
1. Cut at the one `]` (every unit line has exactly one; measured).
2. Split each side into tokens at every run of spaces and no-break spaces (U+00A0). The files put U+00A0 after the bullet, after `+` and the omission sign U+2013, and before the `]`; after it, U+00A0 in 6,853 units and a plain space in 81.
3. Left side: drop the first token (the `marker`); the rest is one reading.
4. Right side: a new reading starts after each token that is a siglum with `;` attached (`Treg;`). A `;` on a Greek word is a Greek question mark and does not split (`Acts.8.36`: `βαπτισθῆναι;`).
5. In each reading the run of sigla at its end is `witnesses`, in printed order, and the tokens before it, joined by one space, are `text`. The text keeps the apparatus signs as printed: `+` (added), U+2013 (left out), `…` (standing for the words between), the SBLGNT sigla, and verse numbers inside a long reading. A text is empty when the witness `⟦WH⟧` stands alone (9 readings, e.g. `Luke.22.43` unit 1).

The sigla are these 13: `WH`, `Treg`, `NIV`, `RP`, `NA28`, `NA27`, `TR`, `WHmarg`, `Tregmarg`, `WHapp`, `Holmes`, `Greeven`, and `⟦WH⟧` (WH inside the double brackets that the SBLGNT text uses for a passage judged not original, texts/README.md; that it means the same here is a reading by analogy, not documented for the apparatus). Measured: outside the six irregular units below, every reading ends in one or more of these, and no other token with a Latin letter occurs in any reading. What they mean:
- texts/README.md and the note that `verse.py apparatus` prints say what WH, Treg, NIV, RP and NA28 are;
- texts/README.md names NA27 and TR but does not expand them;
- no file on disk explains WHmarg, Tregmarg, WHapp, Holmes or Greeven. The cells record them as printed and say nothing about their meaning.

Measured: every unit names WH (plain or in brackets), Treg, NA28 and RP exactly once across its readings. That is a check on the split: a siglum lost into a text, or counted twice, would break it. An edition that a unit does not name is recorded as nothing; the cell does not infer what it reads.

Irregular units (`regular` is false: a reading with no siglum at its end, or a Latin letter in a reading's text). Six; for them `raw` is the record and the split is partial:
- `Matt.23.12` unit 1: RP's reading ends in an English note, "(and re-number SBL v. 13 as 14)";
- `Mark.16.8` unit 2: the last reading is an English note ending "NIV." (the period hides the siglum);
- `John.7.52` unit 2: RP's addition of 7:53 to 8:11 puts its siglum first ("RP:");
- `Acts.16.12` unit 2, `1Cor.6.5` unit 2, `2Pet.3.10` unit 4: a reading ends "em NA28" or "em Holmes", and `em` stays in the text, since no file on disk says what it means.

Test vector. The cell for `Rev.12.18` without its id has these canonical bytes (the characters on both sides of the `]` are U+00A0):

```
{"address":"Rev.12.18","kind":"variant","marker":"18","other_readings":[{"text":"ἐστάθην","witnesses":["RP"]}],"raw":"18 ἐστάθη WH Treg NA28 ] ἐστάθην RP","regular":true,"sblgnt_reading":{"text":"ἐστάθη","witnesses":["WH","Treg","NA28"]},"unit":1,"verse_in_bsb":false,"verse_in_sblgnt":true,"witness":"sblgnt-apparatus"}
```

Its SHA-256, and so the id, is `05bef8a4a7add981ad232c43289bf0dc1d5595be37c1df763432d4763e0ffd40`.

Witness and ledger. The sblgnt-apparatus witness now carries `variant_count` and `root`, the Merkle root of the variant ids in canonical order (section 7); its other fields are as in section 6. Producing the witness produces its variant cells as a set (section 8). The witness changed, so the D2 build appended, with `--reason "run D2: variant cells"`, a spend of `997ab277...` (the run A witness, kept as `spent/997ab277....json`) and a produce of `0fc0af0c...`. The ledger has 9 lines. `--verify` recomputes the variant cells and the witness with its root, and names a differing variant line by address and unit. `--report` prints the counts per book (its check 3). The theme index (section 10) is unaffected: it records only the bsb and sblgnt witness ids.

Values at run D2 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb (unchanged) | 31,102 verses | `f5042e936e459f2b...` | `f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945` |
| sblgnt (unchanged) | 7,939 verses | `b5b05211e58355a6...` | `470d1bc72f6bf1850d5a77a055f903486aadb9d56fdc54fbfd5409aca9e4c206` |
| sblgnt-apparatus | 6,934 variants | `b1d61e3ab03d9b98397856d4ea8c1c46362e52a48e10bcba625da1ee13fb6ab3` | `0fc0af0c415b4108c1fb4c7ed920186b9c517d50d6b51250bc352f08158c0ca5` |

The 6,934 units sit at 4,468 of the 7,939 Greek verses. Per book, units and verses with at least one unit: Matt 827, 562; Mark 930, 507; Luke 1,142, 721; John 773, 509; Acts 1,084, 677; Rom 229, 163; 1Cor 335, 220; 2Cor 177, 120; Gal 87, 65; Eph 90, 70; Phil 47, 36; Col 72, 50; 1Thess 52, 38; 2Thess 30, 22; 1Tim 46, 36; 2Tim 39, 32; Titus 24, 19; Phlm 17, 14; Heb 150, 115; Jas 95, 56; 1Pet 88, 60; 2Pet 48, 32; 1John 67, 50; 2John 14, 9; 3John 10, 8; Jude 20, 13; Rev 441, 264.

Checks at D2:
- In every book, the number of variant cells equals the number of unit lines that `tools/verse.py apparatus` prints, asked verse by verse.
- For every unit, `raw` equals the NFC of the line verse.py prints.
- Every verse cell, and the bsb and sblgnt witness files, are byte for byte as before.
- `--verify`: match. A second build: byte-identical.
- A changed character and a dropped line in `variants-sblgnt.jsonl` each made `--verify` exit 1; the file was then restored byte for byte.

What the variant cells do not prove:
- that an apparatus file is what upstream published (section 9a: the files equal upstream commit d7f35adc... except line ends);
- which reading is original, or what an edition reads where a unit does not name it;
- that the split names the right witnesses in the six irregular units;
- that the apparatus and the text agree. One known place where they do not: the SBLGNT text prints John 7:53 to 8:11 inside `⟦ ⟧`, while the apparatus records the passage only as RP's addition at `John.7.52` unit 2 and has no block from John 7:53 to 8:11.

## 12. Run B1: the Hebrew witness (wlc), heb_address, and the verse map

In one line: each verse of the Hebrew Old Testament is now a cell, named by its hash. The text is the Westminster Leningrad Codex as the Open Scriptures Hebrew Bible encodes it. Each cell keeps its Hebrew verse number, and also names the English verse it belongs to wherever the verse map can say which.

Made by run B1 (2026-11-09), the first half of run B in PROTOCOL.md section 9. Working notes: `texts/B1-progress.md` and `texts/B1-baseline/` (the scripts that made the text files and the map are in `texts/B1-baseline/scripts/`, since B1 added no file to `tools/`). Three earlier statements are now out of date and this section replaces them: the title and section 1 of this file do not list `verses-wlc.jsonl` and `witness-wlc.json`; section 5 says the witness key is bsb or sblgnt; section 6 lists three witnesses.

### 12.1 The source, and what it says about itself

- On disk: `texts/_raw/morphhb/`, 39 OSIS files (one per book, `Gen.xml` to `Mal.xml`), `VerseMap.xml` and `LICENSE.md`, every file dated 2026-11-09 10:31 CT. It is not a git clone: there is no `.git` folder and no README. So no upstream commit is recorded, and none can be recovered from disk. The commit stays an open gap; closing it needs the network (fetch the repository and compare its files with `texts/wlc/source-sha256.txt`), which run B1 did not have.
- What the files say about their version. Every OSIS header records the revision "Updated to WLC version 4.20.", dated 2016.03.03. The newest revision of each book is a release of its morphology, dated between 2017.12.10 and 2019.1.13.
- `LICENSE.md`, read in full and copied byte for byte to `texts/wlc/LICENSE.md` (it contains em dashes; it is upstream's text and is not changed). It says: "This work is based on *The Westminster Leningrad Codex*, which is in the public domain." Its license section is the CC BY 4.0 summary, with this attribution: "You must attribute the work as follows: "Original work of the Open Scriptures Hebrew Bible available at https://github.com/openscriptures/morphhb"." It adds: "You do not have to comply with the license for elements of the material in the public domain or where your use is permitted by an applicable exception or limitation."
- So the witness records the license `CC BY 4.0` (the texts here are extracted from the OSHB's OSIS files), the attribution line word for word, and a `license_note` quoting the public domain sentence. Gate check 9 places it public by its recorded license, as PROTOCOL.md section 4 lists for this source.
- `texts/wlc/source-sha256.txt`: the sha256 of each downloaded file that was read (39 OSIS files, `LICENSE.md`, `VerseMap.xml`), in the `sha256sum` layout. Anyone holding the same download can check the import started from it.

### 12.2 The text files and the morph files

`texts/wlc/<id>.txt`, one per Old Testament book (books.json `hebrew`, set in run B1 for the 39 books; the New Testament books keep null): one verse per line, `<id> <chapter>:<verse><TAB><text>`, Hebrew numbering exactly as the OSIS `osisID` gives it, UTF-8 without BOM, LF, a final LF. 23,213 lines, 929 chapters. Made by `texts/B1-baseline/scripts/import_wlc.py`. The text is built from each verse's children in order:
- a word (`w`): its text as given, with the OSHB's morpheme divider `/` removed (it is markup inside the word). Letters the OSIS marks large, small or suspended stay as letters.
- maqaf (U+05BE), sof pasuq (U+05C3) and paseq (U+05C0): kept as given, including 6 maqafs the OSIS marks as part of the Ketiv.
- left out of the text line, kept in the morph file: the section marks pe (1,181) and samekh (1,981) and the inverted nun (9), which stand around the words, not in them; and every note (4,499, of them 1,260 with a Qere reading).
- a space where the OSIS has whitespace between two children, none where it has none (a word and its maqaf; 12 places where two words are written as one).

Ketiv and Qere. The text line has the Ketiv, the written form, as the OSIS gives it: all 1,268 Ketiv words carry no vowel points or accents (measured). The Qere, the form read aloud, is only in the morph file, inside its note. A quotation of a printed Hebrew Bible that prints the Ketiv with the Qere's vowels will not match those words.

`texts/wlc-morph/<id>.jsonl`: one canonical JSON line per verse, `{"heb_address", "tokens"}`, every child of the verse in order (words with lemma, morph, id and the text with its `/`; segments; notes as a small tree). They are kept for a later run. They are not cells, the witness does not hash them, and nothing in B1 reads them.

### 12.3 NFC

The verse rule (section 4) applies NFC. For Hebrew it changes almost everything: 23,007 of the 23,213 verses, only by reordering combining marks. No length changes and no character is added or lost (measured: every code point count is the same before and after). Unicode gives the points fixed combining classes, so NFC puts a vowel before a dagesh, shin dot, sin dot or meteg that the file has first. Unicode defines the two orders as canonically equivalent; whether every font draws them the same was not checked.

So the cell text and the file bytes differ in 23,007 verses. The text file keeps the source's order. The cell holds the NFC text, as for every witness.

What this means for quotation matching later (run D's rule, section 10). A Hebrew quotation must be put in NFC before it is compared with a cell. `tools/locate.py` already does that to every quotation. `verse.py grep` removes all combining marks, so the order does not matter to it either. A plain byte comparison of a quotation with the text file, instead of the cell, would fail in 99 verses of 100.

### 12.4 Verse cells

`verses-wlc.jsonl`: 23,213 cells, one per Hebrew verse, in canonical Hebrew order (book `order`, then the Hebrew chapter and verse). No field needs a JSON escape (measured: no backslash in the file).

| Field | Value |
|---|---|
| `kind` | `"verse"` |
| `witness` | `"wlc"` |
| `heb_address` | `<book id>.<chapter>.<verse>` in Hebrew numbering, always |
| `address` | the English (BSB) address of the one English verse that holds the whole Hebrew verse, from the map (12.5); `null` when the map gives none |
| `text` | by the normalization rule of section 4 (NFC, trailing spaces stripped; none to strip) |
| `empty` | `true` exactly when `text` is empty (never, measured) |
| `id` | by the id rule (section 3) |

For this witness the key is `heb_address`: a repeated `heb_address` stops the build. `address` may repeat: a psalm title counted as a verse in Hebrew and the first verse after it both have the BSB's verse 1, which prints the title inside verse 1 (Psalm 51: Hebrew 51:1, 51:2 and 51:3 all have `Ps.51.1`). 23,181 cells have an address; 32 are null: the 30 verses of Job 6 (an unmapped chapter) and the 2 Hebrew verses the BSB divides between two of its verses (Ps 13:6, Isa 63:19). An address changes when the map changes, and then the cell's id changes: a better map in a later run is a spend and a produce in the ledger, with its reason.

Test vector. The cell for Hebrew Genesis 1:1 without its id has these canonical bytes:

```
{"address":"Gen.1.1","empty":false,"heb_address":"Gen.1.1","kind":"verse","text":"בְּרֵאשִׁ֖ית בָּרָ֣א אֱלֹהִ֑ים אֵ֥ת הַשָּׁמַ֖יִם וְאֵ֥ת הָאָֽרֶץ׃","witness":"wlc"}
```

Its SHA-256, and so the id, is `0815e83520cddf15de858585a049ff903d370eaac4cdaf71c51ab81a43532163`. The text there is the NFC text, not the file bytes.

### 12.5 The verse map: texts/versification/heb-to-eng.json

One entry per Hebrew verse: `heb`, `eng` (as `address` above), `rule`. Made by `texts/B1-baseline/scripts/build_versemap.py` from the text files, the BSB files and `texts/versification/VerseMap.xml` (a byte copy of the one in the download). Deterministic; it never guesses: an input of an unexpected shape, or a piece of evidence below that no longer holds, stops it. Its header records the rules, the inputs' hashes, the counts and every judgment; each chapter's check is in `chapters`.

What ships with the source. `VerseMap.xml` is the only versification file in the download: 1,978 entries (1,971 "full", 7 "partial"; MECHANIZATION-PLAN.md's 1,979 counted the root element). In its own words it "catalogs versification differences between the Westminster Leningrad Codex (wlc) and the King James Version (kjv)", and "the pre-verse material in Psalms, as listed in the KJV, was not distinguished from the full verses in the WLC". It compares with the KJV, not the BSB.

The rules, in the brief's order of preference:
- **a**, VerseMap.xml, read for the BSB. A verse it lists gets the verse it names (1,972 Hebrew verses). A verse it does not list, in a chapter it touches in either numbering, keeps its number (1,230; marked `unlisted`), because the file lists only the differences. Checked: that reading covers every BSB verse of every English chapter it reaches and names no verse the BSB lacks. The one BSB verse it leaves without Hebrew is Neh 7:68 (the horses and mules; VerseMap maps Hebrew 7:68 to English 7:69), listed in `english_without_hebrew`. The 7 partial entries describe verse divisions inside verses, which counts cannot check, so each was read against the BSB text. The BSB follows the KJV at 4 of them: Hebrew 1Kgs 22:44 is the end of BSB 22:43; Hebrew Isa 63:19 is split between BSB 63:19 and 64:1; Hebrew Ps 13:6 is split between BSB 13:5 and 13:6. The BSB does not follow the KJV at 3: 1Kgs 18:34, 20:3 and 22:21, where it divides as the Hebrew does (for example, BSB 18:34 starts "and said, “Fill four waterpots", the words that start Hebrew 18:34). Those 3 entries are set aside for the BSB, and their verses are read as VerseMap reads any verse it does not list. Each reading is a string test run on every build (`set_aside`, `followed_partials`), and is noted on the verse. A split Hebrew verse gets `eng` null and `split`: its two BSB verses (2 verses).
- **b**, identity: a chapter VerseMap does not touch (for the BSB, so 1Kgs 18 and 20 are here), with equal Hebrew and BSB verse counts, whose two ends pass the anchor check (19,979 verses, 786 chapters).
- **c**, unmapped: every other chapter. One: Job 6 (30 Hebrew verses, 30 BSB), whose end check failed. Its verses have `eng` null; it is listed in `unmapped_chapters`. Read by hand it looks aligned (the tongue of 6:30, the face of 6:28), but rule b requires the check, so it stays unmapped. No chapter with unequal counts is outside rule a.

The anchor check (`texts/B1-baseline/scripts/anchors.py`). It uses only the verse texts, not the morph files.
- Words: a Hebrew word is its consonants (points and accents removed; maqaf, paseq and sof pasuq split words); it also stands for itself without a one-letter prefix (vav, he, bet, lamed, kaf, mem, shin), so "and to Laban" also stands for "Laban". An English word is a run of letters, lowercased unless it is two or more capitals (LORD, GOD).
- A lexicon learned from the texts, not typed in: over the identity candidates (the chapters rule a does not reach, with equal counts; 20,009 verse pairs), Dice(h, e) = 2 co / (n(h) + n(e)), leaving out the book being checked. An anchor is a Hebrew word and an English word of the paired verse with co >= 3 and Dice >= 0.3. Most anchors are names, numbers and common words: Laban, Nebuchadnezzar, thousand, king, God.
- The check at one end of a chapter: over its first 4 BSB verses (and again its last 4), count the Hebrew words with an anchor when each Hebrew verse is paired with the BSB verse of its own number, then with the BSB verse one earlier, then one later (across chapter boundaries within the book). It passes when the own-number count is at least 1 and higher than both shifted counts. Each chapter's three counts and the anchors of its first and last verse are in `chapters`.
- Why 4 verses: tried on the 785 candidates first, a window of 1 verse failed 150 chapters that are aligned, 3 failed 12, 4 failed 1. A control asks the same check of every candidate wrongly shifted by one verse (1,574 shifted alignments, both directions): none passes at both ends, 2 at one end. So the check rejects a one-verse shift every time it was tried, and passes all aligned candidates but Job 6.
- Rule a chapters get the same check, as evidence. Of the 142 English chapters it reaches, 140 pass; the two that do not are Daniel 4 and 5, Daniel's Aramaic, whose words the lexicon barely knows (the lexicon of a book leaves that book out). They stay rule a, with a reading by hand that is a string test on every build: King Nebuchadnezzar at BSB 4:1 and Hebrew 3:31 and at BSB 4:37 and Hebrew 4:34; Belshazzar at BSB 5:1 and Hebrew 5:1; Darius and sixty-two at BSB 5:31 and Hebrew 6:1 (`rule_a_checks_failed`).
- Not a rule, a diagnostic for a reader: inside every mapped chapter, 31 runs of 4 verses score higher shifted than as mapped (`python -I -B texts/B1-baseline/scripts/build_versemap.py . --report`; saved in `texts/B1-baseline/versemap-report.txt`). Most are repeated wording (Exod 28 and 39, Lev 15), Job's poetry and Daniel's Aramaic. None was read as a real misalignment; none was investigated further.

Counts per book (Hebrew verses; rule a, rule b, split, c): Gen 1,533: 87, 1,446; Exod 1,213: 124, 1,089; Lev 859: 49, 810; Num 1,289: 203, 1,086; Deut 959: 202, 757; Josh 658: 0, 658; Judg 618: 0, 618; Ruth 85: 0, 85; 1Sam 811: 109, 702; 2Sam 695: 76, 619; 1Kgs 817: 106, 711; 2Kgs 719: 42, 677; 1Chr 943: 148, 795; 2Chr 822: 72, 750; Ezra 280: 0, 280; Neh 405: 204, 201; Esth 167: 0, 167; Job 1,070: 58, 982, c 30; Ps 2,527: 1,054, 1,472, split 1; Prov 915: 0, 915; Eccl 222: 36, 186; Song 117: 26, 91; Isa 1,291: 72, 1,218, split 1; Jer 1,364: 48, 1,316; Lam 154: 0, 154; Ezek 1,273: 81, 1,192; Dan 357: 126, 231; Hos 197: 85, 112; Joel 73: 53, 20; Amos 146: 0, 146; Obad 21: 0, 21; Jonah 48: 27, 21; Mic 105: 28, 77; Nah 47: 28, 19; Hab 56: 0, 56; Zeph 53: 0, 53; Hag 38: 0, 38; Zech 211: 34, 177; Mal 55: 24, 31. Total 23,213: rule a 3,202 with an address and 2 split, rule b 19,979, unmapped 30. Of the 23,145 BSB Old Testament verses, 23,114 have Hebrew placed at them (whole or split); the other 31 are Job 6 and Neh 7:68.

### 12.6 The witness cell and the ledger

`witness-wlc.json`, fields as in section 6, plus `license_note` and `source_note`. `files`: the 39 `wlc/<id>.txt`, `wlc/LICENSE.md`, `wlc/source-sha256.txt` and `versification/heb-to-eng.json` (every address comes from it, so the witness commits to the map). `verse_count` 23,213 and `root` by section 7 over the verse ids in canonical Hebrew order.

The witness is new, so the build appended one line, by the `--reason` mechanism of section 8 (`python -B tools/build_cells.py --reason "run B1: Hebrew WLC"`; the same build without `--reason` stopped with exit 2 and wrote nothing): `{"cell":"1336bae4...","op":"produce","reason":"run B1: Hebrew WLC"}`. The ledger has 10 lines. The witness order of section 8 is now bsb, sblgnt, sblgnt-apparatus, wlc. `--verify` recomputes the wlc cells from the text files and the map. `--report` check 4 prints the wlc counts.

Values at run B1 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb (unchanged) | 31,102 verses | `f5042e936e459f2b...` | `f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945` |
| sblgnt (unchanged) | 7,939 verses | `b5b05211e58355a6...` | `470d1bc72f6bf1850d5a77a055f903486aadb9d56fdc54fbfd5409aca9e4c206` |
| sblgnt-apparatus (unchanged) | 6,934 variants | `b1d61e3ab03d9b98...` | `0fc0af0c415b4108c1fb4c7ed920186b9c517d50d6b51250bc352f08158c0ca5` |
| wlc | 23,213 verses | `0fa38d7f5a7b3b34ca57a4f1a851c667a2c2e7da4cb81278c23b965853cc2968` | `1336bae4e74a38631281ef736c7f30c4cd73539f58d36ad11cfc4162e2bd75fa` |

### 12.7 The views and the verse tool

- Graph (texts/HYPERGRAPH.md). `tools/build_graph.py` read exactly three witnesses and required them to be the ledger's whole live set, so a fourth live witness stopped it; run B1 changed it (diff in `texts/B1-baseline/build_graph.diff`). It now reads the wlc witness and cells too, and a verse node gains `wlc_cells`: the ids of every wlc cell whose `address` is the node's, in Hebrew order. They are a list beside `cells`, not inside it, because several Hebrew verses can share one address. A wlc cell with a null address stands at no node. 23,110 verse nodes gained the field (23,181 ids); with it dropped, both graph files hash to their values before B1, so nothing else changed. New roots: graph.jsonl `b0080e59161ba1739bf578f880d08f2fefe6e3d3e42561d4ade85a40e7bc7c2b`, graph-public.jsonl `4d12350e79827460283d61872ad1bfa4de27d74cd884cf86448312a4416c88d5`. HYPERGRAPH.md sections 3, 5 and 9 are out of date in exactly these points. The public graph now holds ids of OSHB-derived cells too, so if it is published the attribution in `witness-wlc.json` should go with it, beside the SBLGNT's (a judgment, not a check). `tools/query.py verse` prints `cells` only, so it does not show the Hebrew yet.
- The index (section 10) records only the bsb and sblgnt witness ids, so it is unchanged.
- `tools/verse.py`: an Old Testament passage prints, before each BSB line, the Hebrew verse or verses the map places there, each `[H]` line under its Hebrew number, and says so plainly where it places none. `--greek` prints only the `[H]` lines; `--bsb`, grep, books and apparatus print exactly what they printed before (so their old "Hebrew not on disk yet" notes are stale). See `python -I -B tools/verse.py --help`.

### 12.8 What the Hebrew cells and the map do not prove

- That the download is what openscriptures published: no commit was recorded (12.1).
- That `address` is right where it rests on rule b: the check tests the 4 verses at each end of a chapter, not every verse inside. A difference inside a chapter that leaves both ends and the count alone would not be seen (12.5, the diagnostic).
- That the BSB follows VerseMap where counts cannot show it, beyond the 7 partial entries read by hand.
- Anything about how a verse should be read, or which reading of a Ketiv and Qere is right.

Checks at B1: `build_cells.py --verify`, `build_claims.py --verify`, `check_quotes.py --index themes/01-kingdom-of-god --verify` and `build_graph.py --verify` all match; the gate on theme 1 says READY; every bsb, sblgnt and sblgnt-apparatus cell file and witness file is byte for byte as before; two builds of the text files, the map, the cells and the graphs are byte-identical (`texts/B1-baseline/`).

## 13. Run B2: the Hebrew follow-ups (tools, qere cells, Hebrew grep and quotations, Job 6)

In one line: the Hebrew layer can now be rebuilt from the download by tools alone, and each Ketiv/Qere pair of the WLC is a cell, so the form read aloud stands beside the form written.

Made by run B2 (2026-11-09), the follow-ups run B1 listed. Working notes: `texts/B2-progress.md` and `texts/B2-baseline/`. Section 12 is left as B1 wrote it; these statements in it are now out of date, and this section replaces them:
- 12 (opening) and 12.2, 12.5: the producers live in `tools/` now (13.1). The copies in `texts/B1-baseline/scripts/` are B1's record.
- 12.2: "nothing in B1 reads them" (the morph files). Since B2 the builder reads them to make the qere cells, and the wlc witness hashes them (13.2, 13.3).
- 12.6: the wlc witness lists 81 files now, carries `qere_count` and `qere_root`, and has a new id; the ledger has 12 lines (13.3).
- 12.7: the stale notes of `tools/verse.py` are reworded and its grep searches the Hebrew (13.4); `tools/query.py verse` shows the wlc cells (13.6).

### 13.1 The producers in tools/

- `python -I -B tools/import_wlc.py texts/_raw/morphhb texts` writes `texts/wlc/` (the 39 text files, `LICENSE.md`, `source-sha256.txt`), `texts/wlc-morph/` and `texts/versification/VerseMap.xml`.
- `python -I -B tools/build_verse_map.py .` writes `texts/versification/heb-to-eng.json`; with `--report` it also prints the interior diagnostic (13.7). Its anchor check is `tools/verse_map_anchors.py`, loaded by path, so `-I` works.

They are B1's `import_wlc.py`, `build_versemap.py` and `anchors.py`. Only docstrings and the way the anchor module is loaded changed, nothing they write. The map's header still names B1's paths in `made_by` and `anchor_check.doc`. Those fields are the map's record of what made it, and new paths there would have changed the map's bytes and so the wlc witness; the constants are `MADE_BY` and `ANCHOR_DOC` in the builder.

Proof (`texts/B2-baseline/step1-proof.txt`). First, the moved tools rebuilt the Hebrew layer from `texts/_raw/morphhb` into a scratch folder. Compared file by file with the live files, `texts/wlc/` (41 files), `texts/wlc-morph/` (39), `heb-to-eng.json` and `VerseMap.xml` were byte-identical. Then they rebuilt it in place, and none of the 82 files under those three folders changed (checked against the run's baseline hashes).

`tools/split_bsb.py` used to write `"hebrew": null` for every book, so a rerun would have undone B1's hebrew fields in `texts/books.json`. Shown on a scratch copy: the old script changed exactly the 39 hebrew fields (`texts/B2-baseline/step2-bug-shown.txt`). It now fills the field as it fills `greek` and `apparatus`: `wlc/<id>.txt` when that file exists, else null. Rerun in place: `books.json` byte-identical, no BSB file written.

### 13.2 Qere cells: texts/cells/qere-wlc.jsonl

How the source writes a pair (measured over the morph files, and checked against the OSIS files). The Ketiv words stand in the verse as words of type `x-ketiv`, without points or accents (1,268 words). After them comes a note of type `variant` holding a `catchWord` (the Ketiv again) and one reading of type `x-qere`: the Qere, pointed, each word with its own lemma and morphology. There are 1,260 such notes, and every Ketiv word belongs to one. The verse text keeps the Ketiv (12.2) and is not changed by B2.

File: 1,260 cells, one per such note, at 1,108 Hebrew verses (at most 5 in one verse), in 37 books (none in Jonah and Malachi). Order: book `order`, then the Hebrew chapter and verse, then `position`. Laid out like the other `.jsonl` files (section 1); no field needs a JSON escape (measured: no backslash in the file).

| Field | Value |
|---|---|
| `kind` | `"variant"` (why: below) |
| `witness` | `"wlc"` (the key, as for verse cells) |
| `address` | the English address of the wlc verse cell the pair is in; null where that is null (3 cells: Job 6:2, 6:21, 6:29, in the unmapped chapter) |
| `heb_address` | the Hebrew address of that verse cell |
| `position` | where the pair stands in the verse, in words (rule 6 below) |
| `ketiv` | the written form, as the source gives it (rule 4); `""` for a Qere read where nothing is written |
| `qere` | the form read, as the source gives it (rule 5); `""` for a Ketiv that is not read |
| `id` | by the id rule (section 3) |

Why the kind is `variant`. A Ketiv/Qere pair is a Masoretic variant unit: a note attached to a verse address, with the reading written and the reading read. That is the variant kind of PROTOCOL.md section 3, with its own fields here, as the SBLGNT variant cells have theirs (section 11; the witness key tells the two apart). It also decides the lock check: `tools/gate.py` check 9 gives text cells of the kinds verse and variant the scope of their witness (PROTOCOL.md section 4), and a text cell of any other kind fails it. The brief calls these qere cells, and so does this file.

Reading rules (what `tools/build_cells.py` does; any other shape stops the build with exit 2):
1. The morph file of a book is `wlc-morph/<id>.jsonl`, beside its books.json `hebrew` file. It has one canonical JSON line per Hebrew verse, in the order of the wlc verse cells.
2. A pair is a note whose attrs are exactly `{"type":"variant"}` and that holds one reading of type `x-qere`, at most one `catchWord`, and nothing else. A Qere reading in a note of another kind stops the build (none occurs).
3. The Ketiv of a pair is the run of `x-ketiv` words (with the maqafs marked `x-ketiv`) since the verse began or since the previous pair. Other notes may stand among them: in Job 38:1 and 40:6, a note on a final letter falls between the two Ketiv words; in Jer 48:44, a note that the WLC divides the word falls between the Ketiv and its pair. The `catchWord` must give exactly those words, compared with `/` removed on both sides, because the catchWord of Jer 48:44 leaves out the `/` its word has. A pair with no Ketiv word must have no catchWord, and a Ketiv word with no pair after it stops the build.
4. `ketiv`: the catchWord with the morpheme divider `/` removed (as in the verse text, 12.2), then NFC.
5. `qere`: the reading's words, maqafs and paseqs in order, `/` removed, then NFC. The morph file keeps the parts of a note but drops the spaces between them. So the builder puts the spaces back, by the rule the source follows in all 1,260 readings:
   - one space between two words;
   - no space beside a maqaf;
   - one space before a paseq that follows a word, none after it;
   - no space before a paseq that ends the reading.
   The OSIS files show every case of it: 13 gaps between words, 7 maqafs, 4 paseqs between words (1Chr 27:12, Job 38:1, Job 40:6, Neh 2:13) and 1 paseq at the end (Ps 55:16). So the Qere of Job 38:1 is `מִ֥ן ׀הַסְּעָרָ֗ה`, spaced as the source spaces it. A verse line, by contrast, has a space on both sides of a paseq.
6. `position`: count the verse's words from 1 (its `w` elements in order, the Ketiv words included). For a pair with a Ketiv, the position is the number of its first Ketiv word. A pair with no Ketiv is read between two written words; its position is the number of the word after it. In Judg 20:13 the Qere "sons of" is read before word 15, "Benjamin", so its position is 15. In the verse text, words are separated by a space or a maqaf, except at the 12 places where two words are written as one (12.2). No two pairs of a verse share a position (checked).

NFC (12.3): it changes no `ketiv` (no points) and 647 of the 1,260 `qere` texts, only by reordering marks.

Shapes, words split at a space or a maqaf: a one-word Ketiv read as one word, 1,214; one word read as two, 16; two read as two, 8; two read as one, 7. Read where nothing is written (no Ketiv), 9: Judg 20:13, Ruth 3:5, Ruth 3:17, 2Sam 8:3, 2Sam 16:23, 2Kgs 19:31, 2Kgs 19:37, Jer 31:38, Jer 50:29 (Hebrew numbers). Written and not read (no Qere), 6: Ruth 3:12, 2Kgs 5:18, Jer 38:16, Jer 39:12, Jer 51:3, Ezek 48:16. Per book: Gen 16, Exod 12, Lev 5, Num 9, Deut 25, Josh 32, Judg 20, Ruth 13, 1Sam 70, 2Sam 89, 1Kgs 45, 2Kgs 73, 1Chr 41, 2Chr 38, Ezra 37, Neh 23, Esth 12, Job 53, Ps 68, Prov 69, Eccl 12, Song 4, Isa 53, Jer 141, Lam 22, Ezek 134, Dan 116, Hos 5, Joel 1, Amos 3, Obad 1, Mic 4, Nah 4, Hab 1, Zeph 2, Hag 1, Zech 6 (`--report` check 5).

Checked against the source, not against the morph files: `texts/B2-baseline/scripts/measure_qere_source.py` reads the 39 OSIS files and, verse by verse, compares each cell's `ketiv` with the note's catchWord, its `qere` with the reading laid out with the source's own whitespace, and its `position` with the source's own word count. 1,108 verses, 1,260 pairs: no difference.

Test vector. The cell for Hebrew Genesis 8:17 without its id has these canonical bytes:

```
{"address":"Gen.8.17","heb_address":"Gen.8.17","ketiv":"הוצא","kind":"variant","position":14,"qere":"הַיְצֵ֣א","witness":"wlc"}
```

Its SHA-256, and so the id, is `c528b58418aec427664f04c0118d5fab8276cef6bc8c2708afb6151e340a8b57`.

### 13.3 The witness and the ledger

The wlc witness changed in these fields only: `files` also lists the 39 `wlc-morph/<id>.jsonl` (81 files in all), since the qere cells come from them; `qere_count` (1,260) and `qere_root` (the section 7 root over the qere ids in file order) are new; `source_note` names the tools in `tools/` and the qere cells. The verse cells, their count and their root are unchanged, byte for byte. Producing the witness produces its qere cells as a set, as for its verse cells (section 8).

The build without `--reason` stopped with exit 2 and wrote nothing (`texts/B2-baseline/build-no-reason.txt`). The build with `--reason "run B2: qere cells"` appended a spend of `1336bae4...` (the B1 witness, kept as `spent/1336bae4....json`) and a produce of `d02a5267...`. The ledger has 12 lines. `--verify` recomputes the qere cells from the morph files and the witness with its new fields, and names a differing qere line by its Hebrew address and word. A changed letter and a dropped line in `qere-wlc.jsonl` each made it exit 1; the file was restored byte for byte (`texts/B2-baseline/tamper-qere.txt`). Every other cell file and witness file is byte for byte as before.

Values at run B2 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb (unchanged) | 31,102 verses | `f5042e936e459f2b...` | `f742c3b9d7dbd615858e5e1b75d4b0584c0c412aef5e6beddb8de9e4f0b7a945` |
| sblgnt (unchanged) | 7,939 verses | `b5b05211e58355a6...` | `470d1bc72f6bf1850d5a77a055f903486aadb9d56fdc54fbfd5409aca9e4c206` |
| sblgnt-apparatus (unchanged) | 6,934 variants | `b1d61e3ab03d9b98...` | `0fc0af0c415b4108c1fb4c7ed920186b9c517d50d6b51250bc352f08158c0ca5` |
| wlc | 23,213 verses (root unchanged); 1,260 qere cells, qere_root `3afb6952c1bb0320cdac8dd4071d7f2aa5b427a2b1288c2c165c17a366562c3a` | `0fa38d7f5a7b3b34...` | `d02a526783be2791750399b4af9d8666ec78377a541c99d75192bd98f29ac085` |

The theme index (section 10) records only the bsb and sblgnt witness ids, so it is unchanged. The graph files hold no witness id, so they are unchanged too (13.6).

### 13.4 The verse tool

`tools/verse.py` (`python -I -B tools/verse.py --help`):
- After the `[H]` line of a Hebrew verse that has a pair, a passage prints one `[K]` line naming the word numbers of its pairs. With `--qere` it prints instead one `[Q]` line per pair: the word number, the Ketiv and the Qere ("none" where the cell has `""`). `--qere` changes nothing else, and nothing under `--bsb`. The same lines follow each `[H]` line of a Hebrew grep.
- grep: a term containing a Hebrew letter searches the Hebrew of the Old Testament books in the scope, points and accents removed from both sides as the Greek grep removes accents, verse by verse in Hebrew numbering. Each hit prints its `[H]` line and the BSB verse or verses the map places it at, or says it places none (Job 6). The text searched is the Ketiv. Checked against the cells, independently of verse.py: the same counts in every Hebrew grep of the regression set (`texts/B2-baseline/hebrew-grep-check.txt`; for example, `grep אלהים ot` finds 1,082 verses in 29 books).
- The notes that said the Hebrew is not on disk are reworded: `--bsb` in the Old Testament, `books` (whose Old Testament rows now say `Heb+BSB`, and whose last line names the Hebrew on disk), and grep with a term that has no Hebrew letter, in a scope with no New Testament book (stdout) or with some (stderr).
- Regression (`texts/B2-baseline/verse-compare.txt`): B1's 53 cases and 38 added ones, run on the verse.py of before B2 and on the new one. Every New Testament and Gospel case is byte-identical, as is every Old Testament passage whose verses have no pair. What changed, and why, is listed in 13.8.

Spot prints (`--qere`):

```
Gen 8:17 [Q] word 14: Ketiv הוצא; Qere הַיְצֵ֣א
Judg 16:25 [Q] word 2: Ketiv כי טוב; Qere כְּט֣וֹב
Judg 16:25 [Q] word 13: Ketiv האסירים; Qere הָאֲסוּרִ֗ים
Job 38:1 [Q] word 5: Ketiv מנ הסערה; Qere מִ֥ן ׀הַסְּעָרָ֗ה
```

### 13.5 Hebrew quotations: tools/locate.py

A quotation in Hebrew letters is now searched in the wlc verse cells. (A quotation with a Greek letter still goes to the SBLGNT, and any other to the BSB.) The search works as the Greek one does (section 10):
- the quotation gets NFC, then the checker's `norm()`. NFC puts its points and accents in the cells' order (12.3), so a quotation typed in the text file's order is found too;
- the cells are joined book by book in Hebrew order, and a match is a plain substring match;
- Hebrew has no case, so the first-letter flip of run P2 adds nothing.

The cells hold the Ketiv, so a quotation that prints a Qere is not found, and neither is one without the accents.

What a Hebrew occurrence reports:
- its cells are `(heb_address, id)` pairs, in Hebrew order, since `heb_address` is the key of a wlc cell;
- its first and last verse are the English addresses of its first and last cell, because references are in English numbering. Within a book, those addresses never go down in Hebrew order (measured), so first comes before last;
- if a cell it touches has no English address (Job 6, Ps 13:6, Isa 63:19), it gets the place (0, 0), which lies inside no reference, so it is never IN-CITED;
- its label is the Hebrew address, with the English one after it when they differ: `Mal.3.23 (BSB Mal.4.5)`.

The wlc cells are read only when a Hebrew quotation comes. `witness_id` still lists only bsb and sblgnt (the wlc id is in `hebrew_witness_id`), so an index of a theme that quotes no Hebrew is unchanged.

What this makes possible: a study that quotes the Hebrew can be checked against the verse it cites, as quotations of the English and the Greek already are.

Proof for theme 1. Its 15 `.md` files contain no character of the Hebrew blocks at all (U+0590 to U+05FF, U+FB1D to U+FB4F), so no quotation in them can go to the wlc. The default `check_quotes.py` output and the `--locate` output on all 15 files are byte-identical to the run's baseline (`texts/B2-baseline/step5-proof.txt`). No verdict changed, and `--index --verify` still says match.

Test. `texts/B2-baseline/scripts/hebrew_locate_test.py` writes 12 Hebrew quotations taken from the cells, each with a reference, and the verdict each should get. All 12 verdicts came out as expected (`texts/B2-baseline/hebrew-locate-test.txt`):
- IN-CITED: Gen 1:1; Hebrew Mal 3:23 cited as Malachi 4:5; Hebrew Joel 3:1 cited as Joel 2:28; two verses cited as Genesis 1:1-2; Psalm 51's title and first verse cited as Psalm 51:1; Gen 1:1 typed in the file's order; the Ketiv of Gen 8:17 in its context;
- ELSEWHERE: Gen 1:1 cited as 1:3; Job 6:2 cited as Job 6:2 (unmapped);
- NO-REF: one with no reference;
- NOT-FOUND: Gen 1:1 without its accents; Gen 8:17 with the Qere in place of the Ketiv.

Former limit, fixed by run B3 (2026-11-09). `check_quotes.py --index` used to stop with a KeyError (`'wlc'`) on a folder where a Hebrew quotation is found (`texts/B2-baseline/hebrew-index-limit.txt`). Now an index that finds a Hebrew quotation records the wlc witness id and a "wlc" table of cells, and lists each wlc occurrence by its Hebrew address. An index with no Hebrew quotation gains neither, so theme 1's index.json stayed byte-identical. One limit remains: tools/build_graph.py stops rather than place a claim whose quotation was found only at a Hebrew address, so that no claim is attached to the wrong verse. No claim quotes Hebrew today.

### 13.6 The graph and the query tool

The graph files did not change. They hold no witness id, and the wlc verse cells are byte for byte as before. So two rebuilds gave the same bytes as before the run (run B1's values), and `--verify` matched.

`tools/query.py verse` now prints the ids in a verse node's `wlc_cells`, one line each. When there is more than one, it says how many (`verse Ps.51.1` prints three). Every other query output is byte-identical (`texts/B2-baseline/query-compare.txt`).

texts/HYPERGRAPH.md is brought up to date in sections 1, 3, 5, 7, 8 and 9. They now describe `wlc_cells`, the graph's values after run B1, the query, and what the graph still lacks: the Hebrew numbering, the 32 wlc cells with no English address, and the qere cells.

### 13.7 Job 6, and the 31 places the map's diagnostic flags

**Job 6: why it failed, and the decision.** Rule b's end check looks at the last 4 verses. There, the Hebrew as mapped shares 2 anchored words with the BSB. Shifted one verse earlier, it shares 3; shifted one later, 1. A pass needs the mapped count to be the highest, so the check failed. The words show why (`texts/B2-baseline/job6-anchors.txt`):
- Job's poetry gives the lexicon little to hold on to: Hebrew 6:27 and 6:29 have no anchored word against their own BSB verses;
- Hebrew 6:29 (שֻׁבוּ־נָא, "turn, please") gets two anchors against BSB 6:28: נא with "please" and אל with "to". The BSB says "please" in 6:28, where it renders הוֹאִילוּ, but "Reconsider" in 6:29;
- לא ("not") finds "not" in BSB 6:29, 6:30 and 7:1 alike.

Over the whole chapter the mapped pairing wins clearly: 30 anchored words, against 8 one verse earlier and 4 one later. The chapter's first window passes (3, 7, 1). Read by hand, the last five verses line up one to one: 6:26 words and wind, 6:27 the orphan, 6:28 "your face", 6:29 the two calls to turn back and "my righteousness", 6:30 the tongue and the palate. B1 noted the same reading.

Job 6 stays unmapped, for three reasons:
1. The documented rule fails. Rule b, as B1 specified and validated it, uses a window of 4 verses, and Job 6 fails it.
2. The source's own map is silent. VerseMap.xml has no entry for Job 6, and B1's rules read its silence as "keeps its number" only in the chapters it touches.
3. A longer window would pass, but that would be a different rule, chosen after seeing this chapter. Run B2 reran the end check on all 787 candidate chapters with other windows (`texts/B2-baseline/job6-windows.txt`):
   - a window of 3 fails 11 chapters;
   - 4 and 5 fail Job 6 only;
   - 6 fails Job 19 only, and 7 fails Job 23 only;
   - 8 fails none.
   With every window, the shifted control (1,574 alignments) has no false pass at both ends. Job 6's last end passes from a window of 6 up (`texts/B2-baseline/job6-window-scores.txt`). One verse more or less changes the verdict for Job 6, 19 and 23, which shows how thin the evidence is in Job's poetry.

So `texts/versification/` is unchanged. Two ways to map Job 6 later, both decisions for the session, not this run:
- adopt a window of 8 for rule b in every chapter. It is the smallest window here that passes every candidate, with no false pass in the control. It would rewrite every chapter's check record in the map, and the map is in the wlc witness, so it needs a spend and a produce;
- or allow a reading by hand, written as string tests like B1's READINGS, for a rule b chapter. Today the rules allow that only for chapters under rule a.

**The 31 interior windows.** `--report` flags every run of 4 English verses, inside a mapped chapter, whose Hebrew scores higher against the BSB shifted by one verse than as mapped. It is a diagnostic, not a rule. `texts/B2-baseline/scripts/interior.py` recomputes the same 31 windows with the builder's own lexicon and prints the anchors behind each shift (`texts/B2-baseline/interior-windows.txt`). The windows overlap, so they fall at 18 places. For each place, `texts/B2-baseline/scripts/read_places.py` printed every verse, BSB and Hebrew, as the map pairs them (`texts/B2-baseline/read-places-1.txt` to `-4.txt`). Run B2 read each pair. At all 18 places, each Hebrew verse says what its BSB verse says, from its first words to its last. In 9 windows every anchor that favors the shift is a word repeated in the neighboring verse. In the other 22 the extra anchors are of three kinds: common words ("not" 15 times, "on", "for", "to", "me"); associations the lexicon learned from other verses (אל with "said", יטמא with "touches", אמר with "this"); and a theme word the passage repeats in another form ("righteousness" in Ezek 33, "statutes" in Ps 119). None is a misalignment, and the map is unchanged. The causes:

| Place (English numbers) | Rule | Windows | Why the shift scores higher | Reading (each Hebrew verse = its BSB verse) |
|---|---|---|---|---|
| Exod 28:22-26 | b | 2 | the same instructions verse after verse (chains, rings, corners, breastpiece) | 28:22 the braided chains; 28:23 two rings on the two corners; 28:24 the chains on the rings; 28:25 the chain ends on the settings and shoulder pieces; 28:26 two more rings on the inner edge |
| Exod 39:15-19 | b | 2 | the same wording, the work done | 39:15 the chains; 39:16 the settings and two rings; 39:17 the chains on the rings; 39:18 the chain ends; 39:19 two more rings |
| Lev 15:3-7 | b | 2 | each law ends "wash his clothes, bathe in water, unclean until evening"; the lexicon pairs יטמא with "touches" | 15:4 "every bed"; 15:5 "a man who touches his bed"; 15:6 "who sits on the vessel"; 15:7 "who touches the body" |
| Lev 21:3-6 | b | 1 | defile, profane, holy repeated | 21:3 the virgin sister; 21:4 not defile himself; 21:5 no baldness, beard, cuts; 21:6 holy to their God |
| Lev 24:18-21 | b | 1 | 24:21 repeats 24:17-18 (animal, restitution, man, death) | 24:18 animal for animal; 24:19 injures his neighbor; 24:20 fracture for fracture; 24:21 animal and man |
| 1Chr 25:26-30 | b | 2 | the same formula in every verse ("his sons and his brothers, 12"); the names occur once, too rarely to be anchors | 25:26 Mallothi; 25:27 Eliathah; 25:28 Hothir; 25:29 Giddalti; 25:30 Mahazioth, by name in both |
| Job 7:7-10 | b | 1 | poetry, few anchors; "not", "eye" in neighbors | 7:7 my life is wind; 7:8 the eye that sees me; 7:9 the cloud and Sheol; 7:10 he does not return to his house |
| Job 20:15-23 | b | 4 | stomach, swallow, not, repeated across the poem | 20:15 wealth swallowed and vomited; 20:16 cobra poison; 20:17 rivers of honey; 20:18 returns his toil; 20:19 the poor and the house; 20:20 no rest in his belly; 20:21 nothing left; 20:22 in his plenty, distress; 20:23 fills his belly, God's fury |
| Job 23:4-9 | b | 2 | poetry; "case/judge", "not" | 23:4 set out my case; 23:5 know his answer; 23:6 contend in great power; 23:7 an upright man, my judge; 23:8 east and west; 23:9 north and south |
| Ps 27:6-10 | b | 2 | LORD, face, forsake, in neighboring verses | 27:6 my head lifted, sacrifices; 27:7 hear my voice; 27:8 seek his face; 27:9 hide not your face; 27:10 father and mother forsake |
| Ps 119:7-10 | b | 1 | heart, commandments, keep, in neighbors | 119:7 praise with upright heart; 119:8 keep your statutes; 119:9 a young man's way; 119:10 with all my heart |
| Prov 3:21-24 | b | 1 | poetry; "not" | 3:21 my son, keep wisdom; 3:22 life to your soul; 3:23 walk in safety; 3:24 lie down unafraid |
| Ezek 33:13-16 | b | 1 | righteous, wicked, live, die, iniquity, repeated | 33:13 to the righteous, you will live; 33:14 to the wicked, you will die; 33:15 restores a pledge; 33:16 his sins not remembered |
| Dan 4:19-24 (Hebrew 4:16-21) | a | 2 | Aramaic, which the lexicon (learned from the Hebrew books) barely knows | 4:19 Daniel, called Belteshazzar, dismayed; 4:20 the tree you saw; 4:21 its foliage and fruit; 4:22 you, O king, are the tree; 4:23 the watcher; 4:24 this is the interpretation |
| Dan 5:16-20 | a | 2 | Aramaic | 5:16 I have heard of you; 5:17 Daniel answered, keep your gifts; 5:18 the Most High gave Nebuchadnezzar; 5:19 all peoples trembled; 5:20 his heart lifted up |
| Dan 5:23-26 | a | 1 | Aramaic | 5:23 against the Lord of heaven; 5:24 the hand was sent; 5:25 MENE MENE TEKEL PARSIN; 5:26 the interpretation of MENE |
| Dan 6:11-16 (Hebrew 6:12-17) | a | 3 | Aramaic; king, decree, Daniel in every verse | 6:11 the men found Daniel praying; 6:12 the decree and the lions; 6:13 Daniel of the exiles of Judah; 6:14 the king distressed until sunset; 6:15 the law of the Medes and Persians; 6:16 thrown into the den |
| Dan 7:18-21 | b | 1 | Aramaic; one anchor in all | 7:18 the saints receive the kingdom; 7:19 the fourth beast; 7:20 the ten horns; 7:21 the horn makes war on the saints |

The reading is an agent's reading of the Hebrew. The prints are on disk, so anyone can check it.

### 13.8 What changed, and the checks of run B2

Files: changed `tools/build_cells.py`, `tools/locate.py`, `tools/query.py`, `tools/split_bsb.py`, `tools/verse.py`, `texts/cells/CELLS.md` (this section and the Verification record), `texts/cells/ledger.jsonl` (2 lines appended), `texts/cells/witness-wlc.json`, `texts/HYPERGRAPH.md`, `texts/README.md`; new `tools/import_wlc.py`, `tools/build_verse_map.py`, `tools/verse_map_anchors.py`, `texts/cells/qere-wlc.jsonl`, `texts/cells/spent/1336bae4....json`. Nothing under `themes/` changed (`texts/B2-baseline/compare.txt`).

`tools/verse.py`. 91 cases were run on the verse.py of before B2 and the new one: B1's 53, and 38 added. 42 outputs changed (`texts/B2-baseline/verse-compare.txt`), for these reasons:
- `books`: the 39 Old Testament rows say `Heb+BSB` instead of `BSB`, and the last line names the Hebrew on disk instead of "none yet". The New Testament rows are unchanged;
- every `--bsb` passage in the Old Testament (B1's cases 30 to 37): the note line is reworded. In case 37 the Romans lines are unchanged;
- a Hebrew grep (`grep אלהים Gen`, and 8 added cases) now searches the Hebrew, instead of printing that the Hebrew is not on disk. `grep אלהים all` searches the 39 Old Testament books instead of finding nothing in the Greek;
- a term without a Hebrew letter in a scope with no New Testament book (`grep x ot`, and 3 added cases): the note is reworded;
- such a term in the scope all (`grep βασιλε all`, `grep kingdom all`): stdout is identical, and the note on stderr is reworded;
- an Old Testament passage with a Ketiv/Qere verse (`Ps 51:1-4`, and 6 added cases): a `[K]` line follows that verse's `[H]` line;
- `--qere`: 10 added cases, which before run B2 ended in an error, since the flag did not exist. `John 1:1 --qere` now prints exactly what `John 1:1` prints;
- `--help`.

The other 49 cases are byte-identical. Among them is every New Testament and Gospel case of B1's set, and every Old Testament passage whose verses have no pair.

Checks at run B2 (`texts/B2-baseline/`):
- proofs: the Hebrew layer rebuilt from the download by tools alone, byte-identical (13.1); `split_bsb.py` rerun, `books.json` byte-identical (13.1); default `check_quotes.py` and `--locate` outputs on theme 1 byte-identical (13.5);
- `build_cells.py --verify`, `build_claims.py --verify`, `check_quotes.py --index themes/01-kingdom-of-god --verify` and `build_graph.py --verify`: all match (`verify-all.txt`);
- the gate on theme 1: READY, as before (8 PASS, 2 WARN). Check 1 now counts 9 cell files and 12 ledger lines; check 9 counts 70,494 cells, the 1,260 qere cells among them, public by their witness (`after/gate-theme1.txt`);
- two builds of everything this run builds gave the same bytes. A second cell build left every file in `texts/cells/` as it was and appended nothing to the ledger (`two-builds.txt`). The two graph builds matched. The importer and the map builder each ran twice, once into a scratch folder and once in place, with the same output.

What the qere cells do not prove:
- that the source's Ketiv and Qere are right, or which one a reader should follow;
- that the download is what openscriptures published (12.1);
- that the spacing put back into a Qere is the spacing of the Leningrad Codex. It is the spacing of the OSIS files, and the rule reproduces it.

## 14. Run E: cross references (openbible.info), as imported judgment

In one line: each of the 344,799 cross references in the openbible.info data is now a cell, named by its hash, that says in its own fields that it is imported judgment, never what the text says.

Made by run E (2026-11-09; PROTOCOL.md section 9, runs E and F; MECHANIZATION-PLAN.md, (e)). Working notes: `texts/E-progress.md` and `texts/E-baseline/` (scripts in `texts/E-baseline/scripts/`). These earlier statements are now out of date, and this section replaces them: section 1's file table does not list `xref-openbible.jsonl`, `witness-openbible-xref.json` or the view `graph-xref.jsonl`; sections 8 and 12.6 give the witness order as bsb, sblgnt, sblgnt-apparatus, wlc, and it is now bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref; section 8's rule that producing a witness produces its verse cells as a set now covers the xref cells too.

Why this is not the machine interpreting (PROTOCOL.md rule 4). A cross reference records that someone judged two places of the Bible to belong together. The judgment here is the source's: mostly the Treasury of Scripture Knowledge, with votes from openbible.info's readers. The code copies it, keeps its votes and labels it. Each cell carries the label and its scope as fields, so a cell read alone still says what it is (rule 2).

### 14.1 The source and its license

- The license was read before the download, on the page that links the data, https://www.openbible.info/labs/cross-references/, on 2026-11-09 at 19:31 CT (2026-11-10T01:31:37Z). Its words: "Unless otherwise indicated, all content is licensed under a Creative Commons Attribution License." The words "Creative Commons Attribution License" link to http://creativecommons.org/licenses/by/4.0/ (`rel="license"`). So the witness records the license `CC BY 4.0`, the sentence word for word in `license_text`, and the rest in `license_note`. The data file's own first line ends `#www.openbible.info CC-BY 2026-11-09`.
- The same page says: "This data draws primarily from public-domain sources, especially the Treasury of Scripture Knowledge, which provides most of the data. It also includes data (to seed the initial votes) from my Topical Bible and Twitter Bible Search." Its license paragraph adds that Scripture quotations on the site are taken from the ESV (Crossway). The data file holds no Scripture text, only references and votes.
- Attribution. The page prescribes no wording and names no person or copyright holder for the data. The witness's `attribution` line names the work, the site, both links, the license with its link and the changes; `verse.py xref` prints it under every listing. What CC BY 4.0 asks for is stated from memory (`attribution_note`): the legal code is on creativecommons.org, which this run did not read.
- The download went into the new, empty folder `texts/_raw/openbible-xref/`, treated as untrusted data (scripts kept outside it, Python run with -I):

| File in `texts/_raw/openbible-xref/` | What | Fetched | Bytes | sha256 |
|---|---|---|---|---|
| `cross-references-page.html` | the page https://www.openbible.info/labs/cross-references/ | 2026-11-09 19:31:37 CT | 13,828 | `6674984c69a81692978007f81e48f0df1120bde8d594985e8440a460070e873e` |
| `cross-references-page.headers.txt` | its HTTP response headers | same | 526 | `e47d752ce057b8ad8de1964f76b4acd369c822c110c51810805ee712be0820b7` |
| `cross-references.zip` | https://a.openbible.info/data/cross-references.zip, the page's link "Download all the cross-reference data" | 2026-11-09 19:31:58 CT | 1,984,024 | `d31c71a7b124227769a0bc8a24f048f53b327294e47033e64b5d2ae4aaf12b87` |
| `cross-references.zip.headers.txt` | its HTTP response headers: Last-Modified Mon, 09 Nov 2026 09:17:44 GMT, ETag 40c449d6beed8878f78bc4ad8216cd2e | same | 540 | `3c8587d5578ed7b54ecb71880d036fb9f2459fab1bd47df08c67ea57be983008` |
| `unzipped/cross_references.txt` | the zip's one member (zip date 2026-11-09 09:17:42, crc 67505a95), extracted by `texts/E-baseline/scripts/unzip_safe.py`, which refuses absolute or `..` names | | 8,303,274 | `3916a74371a83fb1d461574a970e631957c84879f695c7e67951d078b6ecc315` |

- The file is rebuilt upstream (it was last modified the morning of the download), so the votes are a snapshot of 2026-11-09. A later download will likely differ in votes, and so in the id of every cell whose votes changed.

### 14.2 Reading the file (tools/build_cells.py)

Any other shape stops the build with exit 2; it never guesses.
1. The extracted file must equal, byte for byte, the zip's one member `cross_references.txt`.
2. UTF-8 without BOM, LF line ends, a final LF, and only printable ASCII, TAB and LF (measured: so).
3. Line 1 is the header: `From Verse`, `To Verse`, `Votes` and a note that starts with `#`, separated by TAB. The witness keeps its four fields as `source_header`.
4. Every other line has three fields separated by TAB: from, to, votes. From is one verse, `<book id>.<chapter>.<verse>`. To is one verse, or two joined by one `-` (a range). Votes are an integer in plain form, negative allowed.
5. The book id must be a books.json id, and every reference must be the address of a verse cell (BSB or SBLGNT). The file uses the books.json ids for all 66 books, so the mapping to the base's addresses is the identity: every reference is kept exactly as given, in English numbering, and nothing is renumbered.
6. A range must run forward, its first end before its last in canonical order. It covers the verse cell addresses (BSB and SBLGNT together, which are the verse nodes of the graph) from its first end to its last, inclusive, in canonical order. That list is `to_verses`. The `to_verses` of a single verse is that verse.
7. A (from, to) pair given twice stops the build.
8. Order: canonical order of from, then of the first and of the last verse of to. The source's order within one from verse is not kept. It carries no meaning, and a download with its lines in another order then gives the same file.

### 14.3 The xref cell: texts/cells/xref-openbible.jsonl

344,799 cells, one per line of the source after the header, laid out like the other `.jsonl` files (section 1); 108,285,164 bytes. No field needs a JSON escape (measured: the file has no backslash).

| Field | Value |
|---|---|
| `kind` | `"xref"` |
| `witness` | `"openbible-xref"` (the witness key, as in verse cells) |
| `scope` | `"public"`, as a field. These cells are new, so a scope field changes no existing id (PROTOCOL.md section 4) |
| `from` | the from verse, as given |
| `to` | the to verse or range, as given (`Ps.89.11-Ps.89.12`) |
| `to_verses` | the verse addresses `to` covers (rule 6) |
| `votes` | the votes, as given |
| `label` | always `"imported judgment: crowd-voted cross reference (openbible.info), not a claim of the text"` |
| `id` | by the id rule (section 3) |

Test vector. The first cell, without its id, has these canonical bytes:

```
{"from":"Gen.1.1","kind":"xref","label":"imported judgment: crowd-voted cross reference (openbible.info), not a claim of the text","scope":"public","to":"Exod.20.11","to_verses":["Exod.20.11"],"votes":154,"witness":"openbible-xref"}
```

Its SHA-256, and so the id, is `2d7e9d66c38d473ce8fbee251fa2ab543e782ddec3796b373233eb3fe8424ebe`.

### 14.4 What did not resolve, the ranges, and the numbering

Measured on the download (`python -I -B tools/build_cells.py --report`, check 6). Every range is listed in `texts/E-baseline/ranges.txt`.
- Unresolved references: none. The file has 777,748 references (344,799 from verses, 256,649 single to verses and 88,150 ranges with two ends each). Every book id is a books.json id, and every reference is a verse cell address.
- Ranges: 88,150 of the 344,799 to sides. 87,495 lie within a chapter, 637 run across chapters, and 18 run across books. Each of the 18 runs into the next book in canonical order: Lev 27:34 to Num 1:1; 2 Chr 36 into Ezra 1, six times; Jer 52:1 to Lam 1:5; Hag 2:20 to Zech 1:1; Acts 28:17 to Rom 1:1; Eph 6:23 to Phil 1:2; 1 Thess 5:28 to 2 Thess 1:2; 2 John into 3 John, five times. None runs backward, and none starts and ends at the same verse. Each range is kept as given in `to` and expanded by rule 6; none was shortened, merged, split or renumbered. Expanded, the to sides cover 614,285 verse addresses, and the longest range has 182 verses. 67 ranges cover their own from verse (Lev 3:6 to Lev 3:1-17); they are kept as given.
- Numbering. 5 references use `3John.1.15`, a verse number that only the SBLGNT has; its words are the end of BSB 3 John 1:14 (texts/README.md). They are 4 range ends (2John.1.1-3John.1.15 three times, 2John.1.13-3John.1.15) and 1 from verse (3John.1.15 to John.10.3). They are kept at `3John.1.15`, which is a verse node of the base. Moving them to 3 John 1:14 would be a guess about the source's numbering. 5 ranges cover `Rev.12.18`, also SBLGNT only, inside them: Rev.12.3-Rev.13.2, Rev.12.13-Rev.13.4, Rev.12.17-Rev.13.5, Rev.12.17-Rev.13.4 and Rev.12.17-Rev.13.1. By rule 6 their `to_verses` include it. No reference names a verse the BSB prints empty.
- Assumed, not checked: that an address means the same verse in the source's numbering as in the BSB's. The source has no text to compare. Its references to 3 John 1:15 show only that its 3 John has a verse 15, as the SBLGNT's does.

### 14.5 The witness and the ledger

`witness-openbible-xref.json`: the fields of section 6, plus `license_text`, `license_note`, `attribution_note`, `source_note`, `source_header`, `xref_count` and `root` (section 7, over the xref ids in file order). It has no scope field. A witness takes its scope from the license it records (PROTOCOL.md section 4), and `CC BY 4.0` makes it public. Its `files` are the page, the zip and the extracted file.

The witness is new, so the build appended one line, by the `--reason` mechanism of section 8. The same build without `--reason` stopped with exit 2 and wrote nothing (`texts/E-baseline/build-no-reason.txt`).

```
{"cell":"62cfb3d0384824fa2b5414e1521c83785527aa0410a9008b9cc640e28ded4303","op":"produce","reason":"run E: cross references"}
```

The ledger has 13 lines. Producing the witness produces its xref cells as a set. `--verify` recomputes the xref cells from the download (after checking the extracted file against the zip), compares them with the file, and names a differing xref line by its from and to. `--report` check 6 prints the counts of 14.4.

Values at run E (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb, sblgnt, sblgnt-apparatus, wlc | unchanged (section 13.3) | unchanged | unchanged |
| openbible-xref | 344,799 xref cells | `8783e206a345335d3a14569a74ea52913f5de7afc606d30c80722c60df42e0cf` | `62cfb3d0384824fa2b5414e1521c83785527aa0410a9008b9cc640e28ded4303` |

### 14.6 The tools and the view

- `python -I -B tools/verse.py xref <book> <chapter:verse> [--min N] [--top N]` lists the cross references from one verse, highest votes first (equal votes in the canonical order of the target). Each line ends with the cell's label, and the last line is the witness's attribution. `verse.py xref --help` gives the usage. `verse.py --help` is unchanged on purpose: every invocation that existed before prints what it printed (91 cases, byte for byte).
- `python -B tools/query.py xrefs <address>` lists the cross references from the verse and to it, with votes, cell ids and labels, read from the view below.
- The view `texts/cells/graph-xref.jsonl`, scope public (texts/HYPERGRAPH.md section 13), holds the verse nodes of `graph-public.jsonl` byte for byte and one xref edge per xref cell. Like the other graph files it has no ledger line (PROTOCOL.md section 5). `build_graph.py --verify` recomputes it, and gate check 10 fails unless that verify names it as matching. The cross references are not in `graph.jsonl` or `graph-public.jsonl`, which are byte for byte as before.
- Gate check 9 places each xref cell by its scope field, and the witness by its license.

### 14.7 What the xref cells do not prove

- That a cross reference is right, or what the link between two verses means. Each is someone's judgment, kept with its votes, and the label says so.
- That the votes measure more than how openbible.info's readers had voted by 2026-11-09. A negative count is not a finding that a reference is wrong.
- That the source's verse numbering equals the BSB's at every address (14.4).
- That the zip is what openbible.info serves on another day: the file changes upstream.

### 14.8 Checks of run E

Outputs in `texts/E-baseline/`:
- the license read and recorded before anything was built (`E-progress.md`, step 2); every downloaded file hashed (14.1);
- every reference resolves; every range listed with its handling (`ranges.txt`; `report-cells.txt`, check 6);
- `verse.py xref` checked against the download, independently of the cells, for six verses (`xref-check.txt`);
- build without `--reason`: exit 2, nothing written; build with it: one ledger line, every other cell file byte-identical (`build-no-reason.txt`, `build1.txt`); a second build changed nothing and appended nothing; a changed digit and a dropped line in `xref-openbible.jsonl` each made `--verify` exit 1, and the file was restored byte for byte (`cells-two-builds-and-tamper.txt`);
- the view: two builds byte-identical, `--verify` match, tamper and planted cases (`graph-checks.txt`, `gate-planted.txt`);
- the final state: `after/` (the baseline script run again) and `compare.txt`.

## 15. Run F1: word cells (lemma, Strong's number, morphology), as imported judgment

In one line: every word of the Hebrew Old Testament and of 7,909 of the 7,939 Greek New Testament verses is now a cell, named by its hash, with its lemma and morphology as the source codes them, and each cell says in its own fields that the lemma and morphology are imported judgment, never what the text says.

Made by run F1 (2026-11-09; PROTOCOL.md section 9, run F; MECHANIZATION-PLAN.md, (f)). Working notes: `texts/F1-progress.md` and `texts/F1-baseline/` (scripts in `texts/F1-baseline/scripts/`). These earlier statements are now out of date, and this section replaces them: section 1's file table does not list `words-oshb.jsonl`, `witness-oshb-morph.json`, `words-morphgnt.jsonl`, `witness-morphgnt.json`, or the views `lemma-greek.jsonl` and `lemma-hebrew.jsonl`; sections 8, 12.6 and 14 give the witness order without the two new witnesses, and it is now bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt; section 8's rule that producing a witness produces its cells as a set now covers the word cells too.

Why this is not the machine interpreting (PROTOCOL.md rule 4). A lemma (the dictionary form a word belongs to), a Strong's number and a parsing code are an editor's analysis of the word, not the word. Here the analysis is the source's: MorphGNT's for the Greek, the Open Scriptures Hebrew Bible's for the Hebrew. The code copies it as given and adds none. Each cell carries a fixed label and its scope as fields, so a cell read alone still says what it is (rule 2). The kind `word` is new. PROTOCOL.md rule 4 lists the kinds code may make (witness, verse, variant, index, check, xref) and does not name it; that list is the session's to change (it added xref the same way after run E).

### 15.1 The sources and their licenses

**Greek: MorphGNT's SBLGNT.** The only download of run F1.
- The license was read before anything was built, in `README.md` of https://github.com/morphgnt/sblgnt at its newest commit, on 2026-11-09 at 20:26 CT (2026-11-10T02:26Z). The repository has no LICENSE file, and the GitHub API reports no license for it. Lines 7 to 9 of the README, word for word, with the Markdown links as written: "The SBLGNT text itself is subject to the [SBLGNT EULA](http://sblgnt.com/license/) and the morphological parsing and lemmatization is made available under a [CC-BY-SA License](http://creativecommons.org/licenses/by-sa/3.0/)." The README prescribes this citation: "Tauber, J. K., ed. (2017) _MorphGNT: SBLGNT Edition_. Version 6.12 [Data set]. https://github.com/morphgnt/sblgnt DOI: 10.5281/zenodo.376200".
- So what MorphGNT adds, the lemmas, parts of speech and parsing codes, is licensed CC BY-SA 3.0, a ShareAlike license. **Every file built from it carries the same license, CC BY-SA 3.0**: `words-morphgnt.jsonl`, `witness-morphgnt.json` and the view `lemma-greek.jsonl`. The witness says so in `license_note`, every Greek word cell's label names the license, and every node of the Greek lemma view has a `license` field. A file that joins these with CC BY 4.0 material (a later graph export, say) would have to be offered under CC BY-SA too; no such file exists today, and no older file holds a Greek word cell.
- The text part. The README says the SBLGNT text "is subject to the SBLGNT EULA", the SBLGNT's own license of 2010. Run F1 did not read that page: its network was for MorphGNT only. The base holds the SBLGNT text under CC BY 4.0, from the publisher's own repository (the sblgnt witness, texts/README.md). Word cells are made only for the verses whose MorphGNT words reproduce those verse cells (15.2), so their text is that text. This is a reading, for the session to check: the license of the analysis is clear, and the pointer for the text is older than the publisher's CC BY 4.0 release.
- Scope. PROTOCOL.md section 4 lists the public sources and does not name CC BY-SA. The word cells and the witness carry the scope field `public`: run F1's reading that CC BY-SA 3.0 allows publication with attribution and ShareAlike. For the session to confirm.
- The download went into the new, empty folder `texts/_raw/morphgnt/`, treated as untrusted data (scripts kept outside it, Python run with -I, paths as arguments). It is not a git clone. First the GitHub API: the repository (`api-repo.json`), the commit (`api-commit.json`), the listing of the commit's root tree (`api-contents.json`) and the tags (`api-tags.json`), each with its HTTP headers. Then each file of the listing from `https://raw.githubusercontent.com/morphgnt/sblgnt/aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d/<name>`, from 2026-11-10T02:27:23Z to 02:27:41Z, with its headers in `headers/`. Commit `aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d`, committer date 2024-01-21T23:43:25Z, "Merge pull request #68 from gwd/out/20230506-corrections", tree `c518c6af640829bf882d884559bc8c77a01affec`. The newest tag, 6.12, is the earlier commit `a2afca0e96e367fb2ca113395bae978115942dfb`, so these files are version 6.12 plus later corrections.
- Every file the build reads is checked, on every build, against the git blob id and size the listing gives (`hashlib.sha1("blob <size>\0" + bytes)`): so the files are the commit's blobs byte for byte (`texts/F1-baseline/download-check.txt`, all 28 match). sha256 of the files:

| File in `texts/_raw/morphgnt/` | Bytes | sha256 |
|---|---|---|
| `README.md` | 1,630 | `043bb6c0d654e85fa8a8db19e177ee035623e23b7ff1556e5431ad95184d5830` |
| `api-commit.json` | 20,204 | `249f3db4d0b482e161018198ffca4655dc9b3f18be23094cfddb24c06f726fdc` |
| `api-contents.json` | 29,605 | `1a1b96fba089508214305f7520fae5303567ddd38a35b378d54a67e41e6e305a` |
| `api-repo.json` | 6,549 | `e64691f2c253a17ed8a998752ec86a5adb5b2c1544f7d6ae7b28331b0c029a73` |
| `api-tags.json` | 5,931 | `6af416d7f43f5e65ff2525fb9639b57486448616dfcf85270243f55ccffef76e` |
| `61-Mt-morphgnt.txt` | 1,188,216 | `95b360228bedd1c2d06655469111d3f028a4ce1d46939d440ed549feee8b73ec` |
| `62-Mk-morphgnt.txt` | 742,563 | `4a2d2365cfe3e8d6c20b7c130c2c46363fa4459c3a6004992eba0a18231b183e` |
| `63-Lk-morphgnt.txt` | 1,265,076 | `a6f10ccf27a905f21ecbec96c3c01f220c39dd37aae118022113a52dfeb7528e` |
| `64-Jn-morphgnt.txt` | 964,787 | `1b1de3e48e3f3d212ba19c76e5b2f1749833f888f5b52513099ec13cc01b619c` |
| `65-Ac-morphgnt.txt` | 1,228,900 | `04349afeba263d667698b37d39465d746530434b455fb6ac2941ec5c59fb85ca` |
| `66-Ro-morphgnt.txt` | 452,306 | `364b3b57c70e731920c7fa8a61f09ecd53eed858f7f3590596066484d0638cc6` |
| `67-1Co-morphgnt.txt` | 435,113 | `5233a5b099e2499baed34ec2d6f53ae44545d532a7e2fb12acafcf39ff6fdbf3` |
| `68-2Co-morphgnt.txt` | 291,615 | `1742d5076780a5338a858f2d83e615c87b2412cbefa56a4b8e14aa2c0ce326c4` |
| `69-Ga-morphgnt.txt` | 145,242 | `ec249897464e8e8992e4869645471d6f3372e7373ba3a5d429516946d8cffada` |
| `70-Eph-morphgnt.txt` | 156,655 | `9f6444d3aff9791817c2ad84d8ff5b1c229d18a4e9ab07e5066ceb0068dee397` |
| `71-Php-morphgnt.txt` | 105,215 | `6e6133fba46c164c16264c4d9563b30d5634effba5792419f8ed5d5ec08961a4` |
| `72-Col-morphgnt.txt` | 102,848 | `21e18b4310ce953cd786f8466824f24795cb46ef149dc501a330d55a05f7346a` |
| `73-1Th-morphgnt.txt` | 96,313 | `e322ec075748e81897dc0a2b87a821ee78e200f6ba833bbba07607e55a3c68d5` |
| `74-2Th-morphgnt.txt` | 53,237 | `309ba3338e0ccf2219bea7ee49f1e63bbefc1edcceedc5527c79395fd6b0bc19` |
| `75-1Ti-morphgnt.txt` | 110,719 | `b4a6a446d163b8b651ba11119bbc211b4e14cb12871b48df175adb88d4f9db97` |
| `76-2Ti-morphgnt.txt` | 83,507 | `8af532322a0693ecb8d34b75c544c3b6a57e76e266be750d62d42bc07385376e` |
| `77-Tit-morphgnt.txt` | 46,382 | `16e9204306d616795f53f8627ff6ea05a80f572d7a21ed23ac7df99c6e00324d` |
| `78-Phm-morphgnt.txt` | 21,103 | `e302779406b5405e8ff82a0dc2ded5ab49951f0d6245fe86894100bd83c51e33` |
| `79-Heb-morphgnt.txt` | 333,352 | `de7d5c7efe4cdb5e9023c8571c322c3b1a5a817de1d97c3275aef5e154b2756b` |
| `80-Jas-morphgnt.txt` | 114,622 | `205d4cdbb4c89aabd51ebf599fcfa622001af6e64dcd4e5ad487298ee4b7a204` |
| `81-1Pe-morphgnt.txt` | 114,392 | `7eeeecddae91a5d103576f629e4fa536fa2217381f4a83eaa904b63d81ffc0b8` |
| `82-2Pe-morphgnt.txt` | 75,995 | `41c1bb93726bf66e46653bb369850f2e319869375f31746d120276dff73a310a` |
| `83-1Jn-morphgnt.txt` | 130,821 | `99fb0d33100f9df25697e9b9ecaa04c599a277b5f2f65f8ed28e97902fed4df9` |
| `84-2Jn-morphgnt.txt` | 15,330 | `bb90002d6b9bbbc43977a59c85ad04de873750b5e24187da064a319c2acd7fec` |
| `85-3Jn-morphgnt.txt` | 14,477 | `a75df82d9007bb673e7d27bcb86681e011befc24cbaef1c658965803d7ae490a` |
| `86-Jud-morphgnt.txt` | 31,986 | `93c64857b492812544f1c5903bb63b5ec63ee5f32f69dd4c02d9d9c84b84624d` |
| `87-Re-morphgnt.txt` | 616,102 | `5386b17ab6e3a8a68478cb0f4644009f6ad5322f379327629407ffd46a0e6dd3` |

The HTTP header files are hashed in `texts/F1-baseline/download-check.txt`. The witness's `files` hashes the 27 book files, `README.md`, `api-commit.json` and `api-contents.json`.

**Hebrew: the OSHB morphology, already on disk.** No download. The words come from `texts/wlc-morph/<id>.jsonl`, which `tools/import_wlc.py` extracted from the OSIS files in run B1 and kept unused until now (section 12.2). Same source as the wlc witness, so the same license, CC BY 4.0, and the same prescribed attribution line. Every OSIS book file says what the two attributes are: its header declares `<workPrefix path="//w/@lemma" osisWork="Strong"/>`, the work "A Concise Dictionary of the Words in the Hebrew Bible" by James Strong (1894; refSystem `Dict.Strongs`), and `<workPrefix path="//w/@morph" osisWork="OSHM"/>`, the Open Scriptures Hebrew Morphology (rights: Creative Commons Attribution 4.0). So the lemma of a Hebrew word is the OSHB's Strong's-based number for each part of the word. The highest number used is 8674.

### 15.2 The Greek alignment proof

The rule (`alignment_rule` in the witness). For each sblgnt verse cell: the text field (the fourth, "text (including punctuation)") of the MorphGNT lines with its address, in file order, joined by one space and put in NFC, must equal the verse cell's text, with one stated equivalence: U+2019 RIGHT SINGLE QUOTATION MARK is read as U+02BC MODIFIER LETTER APOSTROPHE. That is the elision mark (κατʼ, ἀλλʼ), which MorphGNT writes as U+2019 (1,221 times) and the publisher's files as U+02BC (1,224 times in the verse cells); neither file uses the other character anywhere. Only a verse that passes gets word cells, and its cells keep MorphGNT's characters as given. The comparison is the base's own normalization (NFC; MorphGNT's fields are NFC already, measured) plus that one equivalence. Everything else, the SBLGNT sigla included, must be the same: MorphGNT keeps the sigla in its text field.

Book and address. The n-th MorphGNT file (by its number, 61-Mt to 87-Re) is the n-th New Testament book of books.json, and the first two digits of each of its lines must be n. Chapter and verse are the next two pairs of digits. Every MorphGNT address is an sblgnt verse cell address (checked), and the lines of one verse stand together.

The result, measured by the builder and again by an independent script (`texts/F1-baseline/scripts/greek_alignment_proof.py`, output `texts/F1-baseline/greek-alignment-proof.txt`), over all 7,939 Greek verses:
- 6,822 reproduce exactly; 1,087 more reproduce with the elision mark read as above and differ in nothing else. **7,909 verses reproduce and have word cells.**
- 12 have no MorphGNT line at all: John 7:53 to 8:11, the passage the publisher added to the SBLGNT in v1.2 (2023-07-10, `_raw/sblgnt/README.md`); MorphGNT's text predates it.
- 18 do not reproduce. Each difference, the base's text first:
  - a comma MorphGNT lacks: Matt 21:15 (after Δαυίδ), Mark 4:2 (after πολλά), Luke 18:5 (after αὐτήν), Rev 9:11 (after Ἀβαδδών);
  - a period MorphGNT lacks: Acts 10:29 (after μεταπεμφθείς);
  - the ano teleia MorphGNT lacks, at exactly the 3 places where the publisher's files write it as U+0387 instead of U+00B7 (section 4): Acts 3:25 (after Ἀβραάμ), Jas 2:11 (after εἰπών and after καί);
  - a middle dot only MorphGNT has: Acts 13:43 (after ἔπειθον);
  - sigla: a ⸀ only MorphGNT has (Acts 4:9, before σέσωσται); a ⸀ MorphGNT lacks (1Pet 1:6 before λυπηθέντες, 2Pet 3:16 before στρεβλοῦσιν, 1John 1:7 before δέ, 1John 3:7 before τεκνία); the pair ⸂ ⸃ MorphGNT lacks (2Pet 3:6, around διʼ ὧν); U+2E05 RIGHT DOTTED SUBSTITUTION BRACKET in the base where MorphGNT has U+2E03 (1Cor 13:3, after ἐὰν);
  - a capital MorphGNT writes lowercase: Matt 27:24 (Ἰδὼν), Titus 3:13 (Ζηνᾶν);
  - spacing at the dash (U+2014 EM DASH): Mark 7:19, where the base has the dash directly after "ἐκπορεύεται;" and a space after the dash, and MorphGNT has a space before the dash and none after it, before "⸀καθαρίζων".
- These 30 verses get no word cell. The witness lists each in `verses_without_words`, with one of two reasons ("no MorphGNT line has this address", or "MorphGNT's words, joined, are not the text of the sblgnt verse cell"), and `tools/verse.py words` prints the reason. Which reading is right in the 18 is not decided here: the base's text is the publisher's release of 2022 and 2023, and MorphGNT's is older; where they differ, the cells keep neither.

### 15.3 The Hebrew words

`tools/build_cells.py` reads the 39 morph files. A morph line has every token of one Hebrew verse, in the order of the wlc verse cells (checked). Each word token (`t` = `w`) is one word cell. Before any cell of a verse is made, the verse's text is rebuilt from its tokens by the rule `tools/import_wlc.py` writes the text files with: a word's text with the divider `/` removed; the maqaf, sof pasuq and paseq segments as given; nothing for the section marks pe and samekh, the inverted nun and the notes; one space after a token the source follows with whitespace; runs of spaces made one and the ends stripped. That text, by the verse rule (NFC), must be the wlc verse cell's text. Any difference stops the build. Measured: all 23,213 Hebrew verses rebuild exactly. So every word cell stands in the verse text it claims. The position counts the verse's words from 1, the Ketiv words included, exactly as the qere cells count (section 13.2, rule 6), so a qere cell's position names a word cell. NFC with the `/` kept, then the `/` removed, gives the same text as NFC without it, for every word (measured), so the word cells' text with `/` removed is a piece of the NFC verse text.

What is not copied: the attribute `n` (its meaning is not given on disk), and the 1,278 words inside notes, which are the Qere readings with lemmas and morphology of their own (the qere cells hold their text, section 13.2). A lemma search therefore finds a Ketiv's lemma as the OSHB gives it on the Ketiv word, not the Qere's.

Shapes accepted (any other stops the build): a lemma is parts joined by `/`, each part one lowercase letter, or a number, optionally followed by a space and a lowercase letter or by `+`; a morph begins H (Hebrew) or A (Aramaic) and has no whitespace; a word id is 5 letters or digits (all 305,507 are distinct); a type is absent or `x-ketiv`. Measured over the 421,224 lemma parts: digits only 239,684; digits, a space and a letter 59,072; digits and `+` 800; one letter 121,668 (c 50,992, d 23,974, l 20,773, b 15,782, m 6,389, k 2,958, i 661, s 139). The files on disk do not say what the letters, the letter after a number (1254 a, 1254 b) or the final `+` mean, and the cells keep them as given. From memory, not on disk: the letters are prefix morphemes (c the conjunction vav, d the article, b, k, l and m the prepositions, s the relative, i the interrogative), a letter after a number tells apart words that share one Strong's number, and `+` marks a word that is part of a name of several words. The morph code's parts, joined by `/` like the lemma's, follow the text's `/` parts one for one; a suffix has a morph part and no lemma part.

### 15.4 The word cells

`words-oshb.jsonl`: 305,507 cells, one per Hebrew word, in the order of the wlc verse cells and then of the words. `words-morphgnt.jsonl`: 137,206 cells, one per Greek word of the 7,909 verses, in the canonical order of the sblgnt verse cells and then file order. Both are laid out like the other `.jsonl` files (section 1). No field needs a JSON escape (measured: neither file has a backslash). Sizes: 133,070,150 and 56,046,376 bytes.

Hebrew (witness `oshb-morph`):

| Field | Value |
|---|---|
| `kind` | `"word"` |
| `witness` | `"oshb-morph"` |
| `scope` | `"public"`, as a field: the cells are new, so a scope field changes no existing id (PROTOCOL.md section 4) |
| `heb_address` | the Hebrew address of the wlc verse cell the word stands in |
| `address` | that cell's English address; null where it is null (247 words: Job 6, Ps 13:6, Isa 63:19) |
| `position` | the word's place in the verse, from 1 (15.3) |
| `text` | the word as the source gives it, the morpheme divider `/` kept, in NFC |
| `lemma` | the lemma attribute as given (`b/7225`, `1254 a`, `c/d/776`) |
| `morph` | the morph attribute as given (`HR/Ncfsa`) |
| `type` | `"x-ketiv"` for a Ketiv word (1,268), else null |
| `marks` | the large, small or suspended letters the source marks in the word, `[[type, text]]` with the text in NFC (11 words), else null |
| `source_id` | the OSHB's own word id (`01xeN`), so the word can be found in the OSIS file |
| `label` | always `"imported judgment: morpheme division, lemma (Strong's-based number) and morphology as the OSHB gives them, not a claim of the text"` |
| `id` | by the id rule (section 3) |

Greek (witness `morphgnt`):

| Field | Value |
|---|---|
| `kind`, `scope` | `"word"`, `"public"` |
| `witness` | `"morphgnt"` |
| `address` | the sblgnt verse cell's address |
| `position` | the word's place in the verse, from 1 |
| `text` | field 4, "text (including punctuation)", as given: with punctuation, the SBLGNT sigla and U+2019 as the elision mark |
| `word` | field 5, "word (with punctuation stripped)", as given |
| `normalized` | field 6, "normalized word", as given |
| `lemma` | field 7, "lemma", as given |
| `pos` | field 2, "part of speech", as given (`N-`, `V-`, `RA` and the rest of the README's 13 codes) |
| `parsing` | field 3, "parsing code", as given (8 characters: person, tense, voice, mood, case, number, gender, degree; `-` where none) |
| `label` | always `"imported judgment: lemma, part of speech and parsing as MorphGNT gives them (CC BY-SA 3.0), not a claim of the text"` |
| `id` | by the id rule |

MorphGNT gives no Strong's numbers, so the Greek cells have none. The README's note on the codes: "The part of speech and parsing codes were inherited from the CCAT tagging and will be deprecated in the next major release of MorphGNT."

Test vectors. The first Hebrew word cell (Hebrew Genesis 1:1, word 1) without its id has these canonical bytes:

```
{"address":"Gen.1.1","heb_address":"Gen.1.1","kind":"word","label":"imported judgment: morpheme division, lemma (Strong's-based number) and morphology as the OSHB gives them, not a claim of the text","lemma":"b/7225","marks":null,"morph":"HR/Ncfsa","position":1,"scope":"public","source_id":"01xeN","text":"בְּ/רֵאשִׁ֖ית","type":null,"witness":"oshb-morph"}
```

Its SHA-256, and so the id, is `8d4daa7d6b50ffc070dcfd7a083d35ac12cb0465f0e157862bda65a8b9ded8f6`. The cell for John 1:1, word 1:

```
{"address":"John.1.1","kind":"word","label":"imported judgment: lemma, part of speech and parsing as MorphGNT gives them (CC BY-SA 3.0), not a claim of the text","lemma":"ἐν","normalized":"ἐν","parsing":"--------","pos":"P-","position":1,"scope":"public","text":"Ἐν","witness":"morphgnt","word":"Ἐν"}
```

Its id is `d24d95800f5789f1e8e90210eda05c0d6ce12c9d1ab03652a7093e36976d0460`.

### 15.5 The witnesses and the ledger

`witness-oshb-morph.json`: the fields of section 6 (no `verse_count`), plus `scope` (public), `license` (CC BY 4.0), `license_note`, `attribution` (the OSHB's prescribed line), `source_note`, `word_count`, `root` (section 7, over the word ids in file order) and `checked_against`: `{"wlc": <the wlc witness id>}`, the witness whose verse cells the words rebuild. Its `files` are the 39 morph files.

`witness-morphgnt.json`: the same, with `license` CC BY-SA 3.0, `license_text` (the README sentence), `license_note` (the ShareAlike, EULA and scope notes of 15.1), `attribution` (the README's citation, the commit, the license, the changes, then the SBLGNT's own attribution line), `commit`, `alignment_rule` (15.2), `verses_with_words` (7,909), `verses_without_words` (the 30 of 15.2, each with its reason) and `checked_against`: `{"sblgnt": <the sblgnt witness id>}`. Its `files` are the 27 book files, `README.md`, `api-commit.json` and `api-contents.json`.

Both witnesses carry a scope field, as their word cells do, since they are new. So gate check 9 places them by that field, not by the license rule, and its scope rule needed no change (texts/GATE.md). If the wlc or the sblgnt witness changes, `checked_against` changes the word witness's id too, and the next build records it as a spend and a produce.

Each witness is new, so each build appended one produce line, by the `--reason` mechanism of section 8. The Hebrew half was built first, then the Greek half, each with its own reason; each build without `--reason` stopped with exit 2 and wrote nothing (`texts/F1-baseline/build-hebrew-no-reason.txt`, `build-greek-no-reason.txt`):

```
{"cell":"56344d051a742ba39488bd2443b230a9898031974cec305e0845502fd154fea4","op":"produce","reason":"run F1: Hebrew words"}
{"cell":"f2499ab2742ea778c5b3f6d7795b547e87edbf02ce7a146d6392884d2cbda3f2","op":"produce","reason":"run F1: Greek words"}
```

The ledger has 15 lines. `--verify` recomputes both sets of word cells (the Greek from the download, after the blob check; the Hebrew from the morph files, after the rebuild check) and names a differing word line by its address and word number. `--report` check 7 prints the counts of 15.7.

Values at run F1 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref | unchanged (sections 13.3, 14.5) | unchanged | unchanged |
| oshb-morph | 305,507 word cells | `f54ff341edff470d76050a0750f50be4308cac9b6d6e654830759521256d1287` | `56344d051a742ba39488bd2443b230a9898031974cec305e0845502fd154fea4` |
| morphgnt | 137,206 word cells | `4040ff51b47b21024970b3d554f0d2d243e78dc6594f144140cec631a75e8537` | `f2499ab2742ea778c5b3f6d7795b547e87edbf02ce7a146d6392884d2cbda3f2` |

### 15.6 The lemma views and the tools

- Two views, `texts/cells/lemma-greek.jsonl` and `texts/cells/lemma-hebrew.jsonl` (texts/HYPERGRAPH.md section 14): one line per lemma, the verses where it stands and the number of its words in each. `tools/build_graph.py` writes them from the word cells and `--verify` recomputes them byte for byte. They are views, so no ledger line (PROTOCOL.md section 5). Gate check 10 fails unless that verify names both as matching, and check 9 reads them as public exports.
- `python -I -B tools/verse.py words <book> <ref> [...]`: each word with its lemma, Strong's number (Hebrew) and parsing; `verse.py words --help`. `python -I -B tools/verse.py lemma <lemma or number> [--limit N]`: the verses of a lemma; `verse.py lemma --help`. `verse.py --help` is unchanged on purpose, and every invocation that existed before prints what it printed (97 cases, byte for byte).
- `python -B tools/query.py lemma <lemma or number>`: the same from the view, with the view's root; `query.py lemma --help`. It is read before the argument parser, so every older query invocation, `--help` included, prints what it printed.

### 15.7 Counts

- Words: Old Testament (Hebrew, oshb-morph) 305,507 in 23,213 Hebrew verses (the 39 books; 4,828 words with Aramaic morphology); New Testament (Greek, morphgnt) 137,206 in 7,909 of the 7,939 verses (MorphGNT has 137,554 lines; the 348 lines of the 18 verses that do not reproduce make no cell).
- Per book, Hebrew: Gen 20,612, Exod 16,713, Lev 11,950, Num 16,413, Deut 14,294, Josh 10,051, Judg 9,885, Ruth 1,294, 1Sam 13,264, 2Sam 11,039, 1Kgs 13,140, 2Kgs 12,281, 1Chr 10,747, 2Chr 13,316, Ezra 3,754, Neh 5,312, Esth 3,045, Job 8,343, Ps 19,587, Prov 6,915, Eccl 2,987, Song 1,251, Isa 16,932, Jer 21,836, Lam 1,542, Ezek 18,730, Dan 5,919, Hos 2,381, Joel 957, Amos 2,042, Obad 291, Jonah 688, Mic 1,396, Nah 558, Hab 671, Zeph 767, Hag 600, Zech 3,128, Mal 876.
- Per book, Greek: Matt 18,275, Mark 11,253, Luke 19,428, John 15,438, Acts 18,331, Rom 7,055, 1Cor 6,791, 2Cor 4,473, Gal 2,226, Eph 2,416, Phil 1,626, Col 1,580, 1Thess 1,473, 2Thess 820, 1Tim 1,591, 2Tim 1,235, Titus 648, Phlm 334, Heb 4,935, Jas 1,721, 1Pet 1,667, 2Pet 1,058, 1John 2,095, 2John 245, 3John 219, Jude 459, Rev 9,814.
- Lemmas. Greek: 5,450 distinct lemmas (the most frequent: ὁ 19,718 words, καί 8,953, αὐτός 5,532, σύ 2,889, δέ 2,759). Hebrew: 9,512 distinct lemma parts, of them 9,504 with a number (8,632 distinct numbers: a number can carry several letters, 1254 a and 1254 b) and the 8 prefix letters; the most frequent numbered part is 853 (10,978 words), then 3068 (6,521).
- Two asked for by the brief, each also counted straight from the download by `texts/F1-baseline/scripts/lemma_check.py`, independent of the cells and the views (`texts/F1-baseline/lemma-check.txt`): βασιλεία, 162 words in 154 verses, equal in the download, so none stands in the 30 verses without words; Hebrew 430 (the number of אֱלֹהִים in Gen 1:1), 2,598 words in 2,245 Hebrew verses, all as the part `430`, equal in the OSIS files.

### 15.8 What the word cells do not prove

- That a lemma, a parsing or a Strong's number is right. Each is the source editors' analysis, kept as given, and the label says so.
- That MorphGNT's text and the publisher's agree where they differ (15.2): the 30 verses are left out, not settled.
- That the download is what MorphGNT published on another day: the files are the blobs of one commit, as GitHub served them on 2026-11-09.
- That the OSHB files on disk are what openscriptures published: no commit was recorded for them (section 12.1).
- What the OSHB's letters, suffix letters and `+` mean: not on disk (15.3).
- That the Hebrew Qere readings' own lemmas are counted: they are not (15.3).

### 15.9 Checks of run F1

Outputs in `texts/F1-baseline/`:
- the license read and recorded before anything was built (`texts/F1-progress.md`, step 2); every downloaded file checked against the commit's blob ids and hashed (`download-check.txt`);
- the Greek alignment proof, by an independent script (`greek-alignment-proof.txt`); the Hebrew rebuild of every verse, by the builder on every build;
- builds without `--reason`: exit 2, nothing written; builds with them: one produce line each, every other cell file byte for byte as before (`build-hebrew.txt`, `build-greek.txt`); `--verify` match (`verify-cells-*.txt`);
- the lemma views: two builds byte-identical, `--verify` match, the three older graph files byte for byte as before (`verify-graph-1.txt`, `graphs-before.sha256`);
- the counts of two lemmas from the downloads (`lemma-check.txt`); `verse.py` and `query.py` regression (`verse-regress-*.txt`, `after/`);
- the final state: `after/` (the baseline script run again) and `compare.txt`.

## 16. Run F2: lexicon cells (Strong's dictionaries), and the Greek lemma to Strong's link, as imported judgment

In one line: every entry of the Open Scriptures edition of Strong's Hebrew and Greek dictionaries is now a cell, named by its hash, that says in its own fields that it is a dictionary entry, imported judgment, never what the text says; and a view links each MorphGNT lemma to the Strong's Greek entry with the same lemma, where exactly one entry has it.

Made by run F2 (2026-11-09; PROTOCOL.md section 9, run F; MECHANIZATION-PLAN.md, (f)). Working notes: `texts/F2-progress.md` and `texts/F2-baseline/` (scripts in `texts/F2-baseline/scripts/`). These earlier statements are now out of date, and this section replaces them: section 1's file table does not list `lexicon-strongs-hebrew.jsonl`, `witness-strongs-hebrew.json`, `lexicon-strongs-greek.jsonl`, `witness-strongs-greek.json` or the view `greek-lemma-strongs.jsonl`; sections 8, 12.6, 14 and 15 give the witness order without the two new witnesses, and it is now bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt, strongs-hebrew, strongs-greek; section 8's rule that producing a witness produces its cells as a set now covers the lexicon cells too. Section 15.4 says the Greek word cells carry no Strong's numbers; that stays true of the cells, and the link is a view (16.6).

Why this is not the machine interpreting (PROTOCOL.md rule 4). A dictionary entry is Strong's analysis of a word: its lemma, transliteration, derivation and definitions. The code copies each entry as the Open Scriptures edition gives it, changes nothing but Unicode NFC, and adds the fixed label. The link from a MorphGNT lemma to an entry is an equality of two strings after one stated normalization, never a choice between candidates: a lemma that matches no entry, or several, is linked to none and is listed. The kind `lexicon` is new. PROTOCOL.md rule 4 lists the kinds code may make (witness, verse, variant, index, check, xref, word) and does not name it; that list is the session's to change, as it did for xref and word.

### 16.1 The source and its license

- The license was read before the download, on 2026-11-09 from 21:30 to 21:31 CT (2026-11-10T03:30:45Z to 03:31:22Z by the server's Date headers), from https://github.com/openscriptures/strongs at its newest commit, `0acd2f251c2d35ff8db2dece4e0593979d3ac223` (committer date 2021-07-15T14:50:54Z, "Merge pull request #8 from openscriptures/fix/breading-typo", tree `b1637f2b684791565cbc25765afe119696a67f84`).
- The repository has no license of its own. The GitHub API reports `"license": null` (`api-repo.json`). The commit's tree (`api-tree.json`, the recursive listing, not truncated) has no LICENSE file and no README. `package.json` has no license field.
- Each file states its own terms. They were read from the first 6,144 bytes of each file (`license-probe/`, fetched by HTTP Range before any data file was downloaded whole). Word for word:
  - `greek/strongs-greek-dictionary.js`, line 11 of its top comment: " * Copyright 2009, Open Scriptures. CC-BY-SA. Derived from XML."
  - `hebrew/strongs-hebrew-dictionary.js`, line 9 of its top comment: " * Copyright 2010, Open Scriptures. CC-BY-SA. Derived from XML."
  - `greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml` (the XML version Ulrik Petersen prepared in 2006, version 1.4), in its prologue: "Public Domain -- Copy Freely".
  - `hebrew/StrongHebrewG.xml`, in its OSIS header: `<rights>Public Domain</rights>` for the works Strong and G. A third work it declares, the Theological Wordbook of the Old Testament (Moody, 1980), has `<rights type="x-copyright">Copyright © 1980 by the Moody Bible Iinstitute.</rights>` (as spelled in the file); the file keys it by the `gloss` attribute.
  - `strongs-dictionary.xhtml` and `build.pl`: "GPL 3.0".
- What run F2 imports, and why. It imports the two JS files. Each is flat JSON, so every value can be copied as given; the XML files have mixed markup, which would have to be rendered into text, and that would be composing. The JS files' terms are explicit, CC-BY-SA, with no version stated. They are honored as stated, which is also the strictest of the terms these files carry for this text: attribution and ShareAlike. So each witness records `license` `CC BY-SA (no version stated)`, the line word for word in `license_text` (without its leading ` * `), and the rest in `license_note`. That a statement made in 2009 or 2010 means version 3.0 is a reading, not on disk.
- Scope. The lexicon cells and their witnesses carry the scope field `public`: the reading of CC BY-SA the session confirmed for MorphGNT's CC BY-SA 3.0 (PROTOCOL.md section 4). The terms of every file in the repository (public domain, CC-BY-SA, GPL 3.0) allow publication with attribution, so the scope does not hang on which reading is right. ShareAlike: every file built from the lexicon cells carries CC BY-SA too: the lexicon cells, their witnesses, and the link view (16.6), which also carries MorphGNT's CC BY-SA 3.0. The witness says so in `license_note`, and every node of the view names both licenses.
- Not imported: the TWOT keys of the Hebrew XML (the `gloss` attribute; a copyrighted work), and the Hebrew XML's outline definitions (its `<list>` items). Neither is in the JS files. The two XML files are on disk only for the check in 16.8.
- Attribution. The files prescribe no wording. Each witness's `attribution` names the work and the date its file gives, the JSON edition with its copyright line and license, the repository, the file and the commit, the people the file's comment names (Hebrew: David Instone-Brewer for the source and David Troidl for editing, corrections and Unicode transliterations; Greek: Ulrik Petersen for the XML), and the changes. `verse.py strongs` prints it under every entry, and `verse.py words` under every Greek passage.
- The download went into the new, empty folder `texts/_raw/strongs/`, treated as untrusted data (scripts kept outside it, Python run with -I, paths as arguments). It is not a git clone. First the GitHub API: the repository (`api-repo.json`), the newest commit of master (`api-commit.json`) and the recursive listing of its tree (`api-tree.json`). Then `package.json`, `index.js`, the Greek XML's `README.txt` and the license probes. Then the four data files whole, from `https://raw.githubusercontent.com/openscriptures/strongs/0acd2f251c2d35ff8db2dece4e0593979d3ac223/<path>`, at 03:33:22Z to 03:33:23Z (21:33 CT). Every response's HTTP headers are kept beside it (`headers/`, `license-probe/`).
- Every file the build reads is checked, on every build, against the git blob id and size the tree listing gives (`hashlib.sha1("blob <size>\0" + bytes)`). So the files are the commit's blobs byte for byte. `texts/F2-baseline/download-check.txt` shows all 7 whole files match, and the 4 probes of downloaded files are their first 6,144 bytes. sha256 of the files:

| File in `texts/_raw/strongs/` | Bytes | sha256 |
|---|---|---|
| `api-repo.json` | 6,982 | `8c97e7e635816cb2b19e3d492e486a71142c289a6c11c6989b5b0b86941c88cd` |
| `api-commit.json` | 9,234 | `0fcdb71f452136fa7efddf3671ee80f7357f40ec7abb516273be56f1a3959111` |
| `api-tree.json` | 7,022 | `5bd239e1598267f6f21cb92c93f3ed34703f1308837ff5ec99e04ceaaa8e3d8c` |
| `package.json` | 536 | `ac2db0beaa09679d7a94c071069c71e5987c44f89ad375f57964f47675acb8a5` |
| `index.js` | 174 | `326ee3598c04f31aa307aea85f1fcd8bf2e1644f2b338f2656ec3ce3e13479f3` |
| `hebrew/strongs-hebrew-dictionary.js` | 2,003,130 | `5ce6aeed551c709f49bcfa341cadf2f34bc7599b85d9de9e6ac2ecbf60fc3739` |
| `greek/strongs-greek-dictionary.js` | 1,200,839 | `7624ee738ae47e80f1a352223e28a26d011c9cd4898822cee52f47a010c04efd` |
| `hebrew/StrongHebrewG.xml` | 6,436,400 | `1f9659ea208f4c498843a0280dacb1448627c33ca77712642d8705793ab66061` |
| `greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml` | 2,636,209 | `df928f01b37632f8af9f16289ce58d10b958014cb5dbd1e1ea715a8d311a0625` |
| `greek/StrongsGreekDictionaryXML_1.4/README.txt` | 806 | `d6184a7ee7543fb2d0e4e50aa2e6e5de81edddcf3bd3255304b60e8622a515fc` |

The header files and the six license probes are hashed in `texts/F2-baseline/download-check.txt`. Each witness's `files` hashes its JS file, `api-commit.json`, `api-tree.json` and `package.json`.

### 16.2 Reading the files (tools/build_cells.py)

Any other shape stops the build with exit 2; it never guesses.
1. The two JS files and `package.json` must be the git blobs the tree listing gives. `api-commit.json` and `api-tree.json` must be of the pinned commit, and the listing must not be truncated.
2. No BOM and no CR. The file begins with a comment `/** ... */`. Its license line (Hebrew line 9, Greek line 11) must be ` * ` followed by the recorded `license_text`. The witness keeps the whole comment as `source_header`.
3. After the comment come two LF, `var strongsHebrewDictionary = ` (Greek: `var strongsGreekDictionary = `), one JSON object, and then exactly this tail: `;\n\nmodule.exports = strongsHebrewDictionary;\n` for the Hebrew, `; module.exports = strongsGreekDictionary;` for the Greek (which has no final LF).
4. A JSON object that gives a key twice stops the build. Python's json would otherwise keep the last value without a word.
5. Every key is H (Hebrew) or G (Greek) and a number without a leading zero. Every entry is an object of strings, its keys among the source keys of 16.3, with a lemma that is not blank.
6. Order: by number. The source's order (the Greek file's is not by number) carries no meaning, and a file with its entries in another order gives the same cells.

### 16.3 The lexicon cell: texts/cells/lexicon-strongs-hebrew.jsonl and lexicon-strongs-greek.jsonl

8,674 Hebrew cells (4,413,861 bytes) and 5,523 Greek cells (2,658,553 bytes), one per entry, laid out like the other `.jsonl` files (section 1). No Hebrew value needs a JSON escape (measured: the file has no backslash). 367 Greek cells hold a straight double quote in a definition (`\"abyss\"`), written with Python's escape `\"` as section 2 says; no other escape occurs.

| Field | Value |
|---|---|
| `kind` | `"lexicon"` |
| `witness` | `"strongs-hebrew"` or `"strongs-greek"` (the witness key) |
| `scope` | `"public"`, as a field: the cells are new, so a scope field changes no existing id (PROTOCOL.md section 4) |
| `number` | the entry's key as given (`H430`, `G932`) |
| `lemma` | the source's `lemma` |
| `transliteration` | the source's `xlit` (Hebrew) or `translit` (Greek) |
| `pronunciation` | Hebrew only: the source's `pron` (the Greek file has no such key) |
| `derivation` | the source's `derivation` |
| `definition` | the source's `strongs_def` |
| `kjv_definition` | the source's `kjv_def` (the renderings in the King James Version that Strong lists) |
| `label` | always `"imported judgment: Strong's <year> dictionary entry (Open Scriptures edition), not a claim of the text"`, the year the file's own comment states: 1894 (Hebrew), 1890 (Greek); since run F3 (section 17.7), before it 1890 for both |
| `id` | by the id rule (section 3) |

- Every value is the source's string in Unicode NFC and otherwise as given. A leading space is kept (5,490 Greek definitions begin with one), and so are the source's references to other entries inside a field (`from G935 (βασιλεύς);`, `of Hebrew origin (H01324);` with its zeros). A key the entry lacks gives null: Hebrew `derivation` 4, `kjv_definition` 4; Greek `derivation` 13, `definition` 19, `kjv_definition` 3. The witness's `source_fields` maps each cell field to its source key.
- NFC changes no Greek value. It changes 3,795 Hebrew lemmas, 2,671 derivations and 145 KJV definitions, all in the order of the Hebrew points (the rule the wlc verse cells follow, section 12.3).
- Run F2's label said 1890 for both languages, as its brief fixed it, though the Hebrew file's own comment gives 1894. Since run F3 each label takes the year its file states, and the builder checks that line of the comment (section 17.7 a). The Hebrew witness's `attribution` keeps the date as before.
- Numbers: Hebrew H1 to H8674, none absent. Greek G1 to G5624, 101 absent: G2717 and G3203 to G3302. The Greek XML has entries with those numbers but no Greek word: G2717 is empty, and G3203 to G3302 say "Not Used".
- Lemmas shared by several entries: Hebrew 646 lemmas (1,386 entries); Greek 7 lemmas (14 entries). These are homographs, each with a number of its own.

Test vectors. The Hebrew cell H430 without its id has these canonical bytes:

```
{"definition":"gods in the ordinary sense; but specifically used (in the plural thus, especially with the article) of the supreme God; occasionally applied by way of deference to magistrates; and sometimes as a superlative","derivation":"plural of H433 (אֱלוֹהַּ);","kind":"lexicon","kjv_definition":"angels, [idiom] exceeding, God (gods) (-dess, -ly), [idiom] (very) great, judges, [idiom] mighty.","label":"imported judgment: Strong's 1890 dictionary entry (Open Scriptures edition), not a claim of the text","lemma":"אֱלֹהִים","number":"H430","pronunciation":"el-o-heem'","scope":"public","transliteration":"ʼĕlôhîym","witness":"strongs-hebrew"}
```

Its SHA-256, and so the id, was `0d53a115941de1ba92c8669010271ad6e94095fe3748577ac15376fe276a6031` (run F2). Since run F3 the label in these bytes says 1894 instead of 1890, and the id is `137083a6b4fed9b1abe79427fa8155ae39281c6a4e35248f615b0a02e1b34972`. The Greek cell G932 (unchanged):

```
{"definition":" properly, royalty, i.e. (abstractly) rule, or (concretely) a realm (literally or figuratively)","derivation":"from G935 (βασιλεύς);","kind":"lexicon","kjv_definition":"kingdom, + reign","label":"imported judgment: Strong's 1890 dictionary entry (Open Scriptures edition), not a claim of the text","lemma":"βασιλεία","number":"G932","scope":"public","transliteration":"basileía","witness":"strongs-greek"}
```

Its id is `847f01f8c7e1ea2101a0aed256c4c23e9ec3435226630e950377fde44cbcafbb`.

### 16.4 The witnesses and the ledger

`witness-strongs-hebrew.json` and `witness-strongs-greek.json`: the fields of section 6 (no `verse_count`), plus `scope` (public), `license` (`CC BY-SA (no version stated)`), `license_text`, `license_note`, `attribution`, `source_note`, `source_fields`, `commit`, `source_header` (the file's top comment, whole), `entry_count` and `root` (section 7, over the lexicon cell ids in file order). Their `files` are the JS file, `api-commit.json`, `api-tree.json` and `package.json`. Both carry a scope field, as their cells do, since they are new. So gate check 9 places them by that field, and its scope rule needed no change (texts/GATE.md).

Each witness is new, so each build appended one produce line, by the `--reason` mechanism of section 8. The Hebrew half was built first: for that build the builder's list of Strong's witnesses (`STRONGS_KEYS`) held the Hebrew one alone, and for the second build both. Each build without `--reason` stopped with exit 2 and wrote nothing (`texts/F2-baseline/build-hebrew-no-reason.txt`, `build-greek-no-reason.txt`; the cell files were hashed before each build, and only `ledger.jsonl` changed among them):

```
{"cell":"5532b05484187710df52800f122e060bcfc20bce0308baa0d5d7efaf2d8d43bc","op":"produce","reason":"run F2: Strong's Hebrew"}
{"cell":"f3334df2359368af7cf21200e524e03f6a8330b0213104ebe6fb1a71cce89b8c","op":"produce","reason":"run F2: Strong's Greek"}
```

The ledger has 17 lines. `--verify` recomputes both sets of lexicon cells from the download (after the blob check) and names a differing line by its entry number. `--report` check 8 prints the counts of 16.3 and 16.5.

Values at run F2 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt | unchanged (sections 13.3, 14.5, 15.5) | unchanged | unchanged |
| strongs-hebrew | 8,674 lexicon cells | `20431175ad6f981d533e4db86f538b334151e34beb51907b3086d4385a5032be` | `5532b05484187710df52800f122e060bcfc20bce0308baa0d5d7efaf2d8d43bc` |
| strongs-greek | 5,523 lexicon cells | `188d063ff6cff629b57133fbf1356e9317b6663e8fd0df5c53ebe3201ff96ad6` | `f3334df2359368af7cf21200e524e03f6a8330b0213104ebe6fb1a71cce89b8c` |

Run F3 spent the strongs-hebrew witness above and produced `d162b6b5249d89621320578a327faaaef39a722cc5e2ba76ed6b94c1b2c17b53` (root `a4a5777fa167d7ab2859c68139c1a015f3bae555b565e031000b69bdc1c32f85`), with the label's year corrected (section 17.7 a).

### 16.5 The Hebrew numbers

The OSHB lemmas already carry Strong's-based numbers (section 15.3), so the Hebrew needs no link table, only a check that every number names an entry. The rule, chosen by run F2: a lemma part's Strong's number is its digits. The letter after a number (`1254 a`) and a final `+` (`1177+`) are the OSHB's own marks and not part of the number (what they mean is not on disk; from memory, section 15.3: the letter tells apart words that share one Strong's number, and `+` marks a word that is part of a name of several words). So `1254 a` and `1254 b` both resolve to H1254, and `1177+` to H1177. No number has a leading zero, so the digits are the number as Strong's file writes it after its letter. The `number` field of `lemma-hebrew.jsonl` (texts/HYPERGRAPH.md section 14) is exactly those digits, so the lemma view is the join, and no new view is needed.

Measured by `build_cells.py --report` (check 8) and again by the independent `texts/F2-baseline/scripts/check_b.py` (`texts/F2-baseline/check-b.txt`): 9,504 distinct numbered lemma parts (8,099 digits only, 1,149 with a letter, 256 with `+`; 299,556 words), 8,632 distinct numbers. Every one resolves to a Hebrew lexicon cell; unresolved: none. 42 Hebrew entries are named by no word's lemma part.

### 16.6 The Greek link: the view texts/cells/greek-lemma-strongs.jsonl

MorphGNT gives no Strong's numbers (section 15.4). `tools/build_graph.py` links each MorphGNT lemma to the Strong's Greek lexicon cell whose lemma is the same string after one normalization, applied to both sides:
1. Unicode NFC;
2. then the pair U+1FE4 U+1FE5 (rho with psili, then rho with dasia) read as U+03C1 U+03C1 (rho, rho).

The second step undoes the breathings an older printing puts on a doubled rho inside a word. Strong's lemmas have them in 27 entries (`Γόμοῤῥα`, `παῤῥησία`), always as exactly that pair inside the word. MorphGNT writes plain `ρρ`; it uses U+1FE4 nowhere and U+1FE5 only at the start of a word. Each candidate rule was tested against NFC alone, which links 4,823 lemmas, leaves 7 ambiguous and 620 unlinked (`texts/F2-baseline/survey-link-1.txt`, scripts `survey_link.py` and `survey_rho.py`):
- the doubled rho: links 16 more lemmas (77 words; `παρρησία` 31), unlinks none, makes no key shared by two entries. Applied.
- final sigma (a word-final `σ` read as `ς`): changes nothing on either side. Not needed, so not applied.
- grave read as acute: links nothing more, and makes `τίς` ambiguous, because Strong's writes G5100 `τὶς` with a grave beside G5101 `τίς`. Not applied.
- case: 13 keys become shared, names against common nouns (`Στέφανος` G4736 against `στέφανος` G4735). Not applied.
- accents removed: 43 lemmas become ambiguous. Not applied.
- iota subscript removed (`texts/F2-baseline/survey-subscript.txt`; measured, not applied): would link 22 more lemmas (361 words: `ἀποθνῄσκω` 111, `σῴζω` 105, `Ἡρῴδης` 43), unlink none, and make no key shared. The subscript is a letter written small, not an accent or a breathing, so it lies outside the handling the brief allowed. It is for the session to decide. (Run F3 decided it from evidence and applied it to the link view; section 17.7 c.)

A lemma whose key equals the key of exactly one entry is linked. A key shared by several entries makes the lemma ambiguous, and a key no entry has leaves it unlinked. Ambiguous and unlinked lemmas name no entry; they are kept and listed, never resolved by a guess. Since run F3 the view has two more rules, each from source evidence: the key also drops the iota subscript, and a lemma no entry matches is linked to the number the BSB tables give every word of it they name (section 17.7; texts/HYPERGRAPH.md section 16). The counts below are run F2's.

The view holds one node per lemma of `words-morphgnt.jsonl` (5,450), in code point order of the lemma, the order of `lemma-greek.jsonl`. A node's fields: `element` node, `kind` `strongs-link`, `id` the lemma as the word cells give it, `id_type` lemma, `scope`, `witness` (morphgnt), `lexicon` (strongs-greek), `license` (both: "CC BY-SA 3.0 (the lemma, morphgnt); CC BY-SA (no version stated) (the entry, strongs-greek)"), `key` (the normalized form), `occurrences` (the number of word cells with the lemma), `status` (linked, ambiguous or unlinked), `strongs` (the entry's number, or null), `cell` (the lexicon cell's id, or null), and `candidates`: `[number, cell id]` for every entry with the key, by number (one for linked, several for ambiguous, none for unlinked). A node takes the narrowest scope of the word cells it counts and of its candidates (all public), and the file is written at scope public. It is a view: no ledger line (PROTOCOL.md section 5), recomputed byte for byte by `build_graph.py --verify` (texts/HYPERGRAPH.md section 15).

Counts (from the builder, and recomputed by `check_b.py` from the word cells and the download, independently of the builder: all 5,450 nodes agree):
- linked: 4,839 lemmas, 133,736 of the 137,206 words (97.5 percent);
- ambiguous: 7 lemmas, 55 words, all homographs that Strong numbers apart: `βάτος` G942 G943, `εἴκω` G1502 G1503, `μήν` G3375 G3376, `σύνειμι` G4895 G4896, `ἄπειμι` G548 G549, `ὦ` G5599 G5600, `ῥέω` G4482 G4483;
- unlinked: 604 lemmas, 3,415 words. The twenty with the most words: `τις` (529), `οἶδα` (296), `οὕτω(ς)` (207), `ἀποθνῄσκω` (111), `σῴζω` (105), `φοβέομαι` (95), `Μωϋσῆς` (79), `Ἰερουσαλήμ` (76), `Δαυίδ` (58), `λοιπός` (54), `Ἡρῴδης` (43), `δείκνυμι` (33), `ἐλεάω` (32), `ἔξεστι(ν)` (31), `ἐπικαλέω` (30), `Ἠλίας` (29), `Βαρναβᾶς` (27), `Μαριάμ` (26), `πίμπλημι` (24), `ζῷον` (23).
- The first twenty of each list in code point order are in `check-b.txt`. Read from the lists, not counted one by one: the unlinked are mostly the same word written otherwise in the two sources, a name (`Δαυίδ` against Strong's `Δαβίδ` G1138), another headword form, an accent, or the iota subscript. The most frequent, `τις`, has its entry as G5100 `τὶς`, with a grave, which no rule that keeps accents can match.

### 16.7 The tools

- `python -I -B tools/verse.py strongs <H or G and a number>` prints the lexicon cell field by field, with its id and label, then the count of verses where the entry occurs: for a Greek entry, the verses of every MorphGNT lemma the link view links to it (from `lemma-greek.jsonl`), counted in the 7,909 Greek verses that have word cells; an ambiguous lemma that matches the entry is named and not counted. For a Hebrew entry, the Hebrew verses of every OSHB lemma part with its number (from `lemma-hebrew.jsonl`, by the rule of 16.5). The last line is the witness's attribution. `verse.py strongs --help` gives the usage. Examples: `strongs G932` gives `βασιλεία`, 154 verses, 162 words; `strongs H430` gives `אֱלֹהִים`, 2,245 Hebrew verses, 2,598 words. These equal run F1's counts of the same lemmas (section 15.7).
- `python -I -B tools/verse.py words <ref>` prints on each Greek word line, after the lemma, `Strong's <number>` where the lemma is linked, or `Strong's none (unlinked)`, or `Strong's none (ambiguous: G942 G943)`. The Greek header line is reworded to say where the number comes from, and a source line for the Strong's Greek dictionary follows MorphGNT's. Hebrew passages print exactly what they printed. `verse.py words --help` is reworded for the Greek. Every other invocation that existed before prints what it printed (texts/F2-baseline/regress-*.txt, words-strip-check.txt).
- `python -B tools/query.py strongs <number>` prints the lexicon cell, then the link view nodes that name the entry (Greek) or the lemma parts with its number (Hebrew), each with its verses, and the roots of the views it read. It is the one query command that reads cells (the lexicon cells). It is read before the argument parser, so every older invocation, `--help` included, prints what it printed.

### 16.8 Checks of run F2

Outputs in `texts/F2-baseline/`:
- the license read and recorded before the download (`texts/F2-progress.md`, step 3; `license-probe/` in the download); every file checked against the commit's blob ids and hashed (`download-check.txt`);
- builds without `--reason`: exit 2, nothing written; builds with them: one produce line each, every other cell file byte for byte as before (`build-hebrew*.txt`, `build-greek*.txt`, `cells-before-*-build.sha256`); `--verify` match (`verify-cells-1.txt`); `--report` (`report-cells.txt`);
- `check-b.txt` (`scripts/check_b.py`, independent of the builders): every lexicon cell equals the source value it names, the JS parsed another way; the JS lemmas equal the lemmas of the XML they are derived from (Greek 5,523 of 5,523, Hebrew 8,674 of 8,674; information only); the link view agrees with a recomputation for all 5,450 lemmas; the Hebrew numbers all resolve;
- the link view: two builds byte-identical, `--verify` match, the five older views byte for byte as before (`graph-build1.txt`, `graph-build2.txt`, `verify-graph-1.txt`, `graphs-before.sha256`);
- the gate on theme 1 after the views change: READY (`gate-after-step6.txt`);
- `verse.py` and `query.py` regression against `before/` (`regress-*.txt`, `words-strip-check.txt`);
- the final state: `after/` (the baseline script run again) and `compare.txt`.

### 16.9 What the lexicon cells and the link do not prove

- That an entry is right. Each is Strong's analysis (the Greek of 1890; the Hebrew file gives 1894), with the corrections of the edition's editors, kept as given; the label says so.
- That the license reading is right: the repository has no license of its own, the files' terms differ, and the version of CC-BY-SA is not stated (16.1).
- That a linked MorphGNT lemma and its entry are the same word. The link proves equal spelling after the normalization, nothing more. A MorphGNT lemma that meant another word than a Strong's entry of the same spelling would be linked wrongly; no such case was looked for.
- That an unlinked lemma has no entry. Many have one under another spelling (16.6), and an ambiguous lemma has more than one.
- That a count of verses for a Greek entry is the count of the word in the New Testament: it counts the 7,909 verses with word cells, and only the linked lemmas.
- That the download is what Open Scriptures published on another day: the files are the blobs of one commit, as GitHub served them on 2026-11-09.

## 17. Run F3: link cells (the BSB translation tables), as imported judgment

In one line: in 30,327 of the 31,102 BSB verses, every Hebrew or Greek word cell is now named by a link cell that holds the English the BSB translators set against that word, where it stands in the verse, and the Strong's number their tables give; each cell says in its own fields that this is the translators' alignment, imported as given, not what the text says.

Made by run F3 (2026-11-09; QUEUE.md row F3; MECHANIZATION-PLAN.md, (f): the BSB interlinear tables make English to original links "a join rather than a guess"). Working notes: `texts/F3-progress.md` and `texts/F3-baseline/` (scripts in `texts/F3-baseline/scripts/`). These earlier statements are now out of date, and this section replaces them: section 1's file table does not list `links-bsb-tables.jsonl` or `witness-bsb-tables.json`; sections 8 to 16 give the witness order without the new witness, and it is now bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt, strongs-hebrew, strongs-greek, bsb-tables; section 8's rule that producing a witness produces its cells as a set now covers the link cells too. Run F3 also closed three follow-ups of run F2 (17.7), which changed section 16's label and link view.

Why this is not the machine interpreting (PROTOCOL.md rule 4). Which English words render which Hebrew or Greek word is the translators' judgment. The BSB Translation Tables publish it row by row: one row per original word, in the English order of the BSB, with the English set against it and a Strong's number. The code copies each row as given. What it adds is checkable: where the row's English stands in the verse cell (17.3), and which word cell the row's word is (17.4), each by a stated rule that either holds or leaves the verse out. It merges no rows and composes no English. The kind `link` is new. PROTOCOL.md rule 4 lists the kinds code may make (witness, verse, variant, index, check, xref, word, lexicon) and does not name it; that list is the session's to change, as it did for xref, word and lexicon.

### 17.1 The source and its license

- The license was read before the download, on 2026-11-09 from 22:32 to 22:33 CT (2026-11-10T04:32:39Z to 04:33:39Z by the servers' Date headers). bereanbible.com links its "Free Licensing" and "Free Downloads" to the publisher's pages https://berean.bible/licensing.htm and https://berean.bible/downloads.htm.
- https://berean.bible/licensing.htm, word for word: "The Berean Bible and Majority Bible texts are officially placed into the public domain as of April 30, 2023. See terms and conditions." and "Licensing is not required for any use. However, you are welcome to complete the licensing form in order to receive communications as we develop new resources."
- https://berean.bible/terms.htm ("Terms and Conditions", dated April 30, 2023), word for word: "The Berean Bible and Majority Bible texts are officially dedicated to the public domain as of April 30, 2023." "All uses are freely permitted." "Attribution Notice (appreciated but not required): The Holy Bible, Berean Standard Bible, BSB is produced in cooperation with Bible Hub, Discovery Bible, OpenBible.com, and the Berean Bible Translation Committee. This text of God's Word has been dedicated to the public domain." "By definition all public domain materials may be freely reproduced, integrated, and adapted for both free and commercial resources." "For derivative works that vary from the official text, we respectfully request that the Berean name is not used."
- https://berean.bible/downloads.htm lists "BSB Translation Tables - xlsx" and "BSB Translation Tables - tsv" under "Berean Standard Bible (Current, updated to 3rd Printing)", at https://bereanbible.com/bsb_tables.xlsx and https://bereanbible.com/bsb_tables.tsv. The tables file states no terms of its own (its first 8,192 bytes were read first, by HTTP Range: a header row and data rows).
- Reading: clearly open. The publisher dedicates the Berean Bible texts to the public domain and says licensing is not required for any use; the tables are offered as a download of the BSB. That the dedication's "texts" covers the tables is a reading, recorded as such in the witness. Scope public. The request about the Berean name is honored: the link cells change no word of the BSB, and the witness keeps the attribution notice as the terms page gives it.
- The download went into the new, empty folder `texts/_raw/bsb-tables/` (made 04:32:26Z), treated as untrusted data (scripts kept outside it, Python run with -I, paths as arguments). One file of data: the TSV, by HTTPS GET of https://bereanbible.com/bsb_tables.tsv at 2026-11-10T04:34:10Z (22:34 CT), 85,525,369 bytes (the Content-Length), Last-Modified Tue, 27 Oct 2026 22:59:58 GMT. The xlsx (55,461,907 bytes by HEAD) holds the same tables and was not downloaded. The publisher keeps no repository for the file, so its sha256 is the only pin, and the builder checks it on every build. sha256 of every file in the folder (`texts/F3-baseline/download-sha256.txt`):

| File in `texts/_raw/bsb-tables/` | Bytes | sha256 |
|---|---|---|
| `bsb_tables.tsv` | 85,525,369 | `aa2a9a0f004d015738cd1839c7c56c3be2549e0d4f4537090c2017268c223c60` |
| `pages/berean.bible-licensing.htm` | 29,384 | `f4a424f0c5d94138b7f7fe293309b23e170582655ceb1904b45be62002901a14` |
| `pages/berean.bible-terms.htm` | 31,545 | `e9a15ae12bc992c8db6d6ea3efc1467a1ac97e7632cb02ce7267de33f4afd251` |
| `pages/berean.bible-downloads.htm` | 33,548 | `f4ca3b739cf93c413c474d05c8261dd577376b3421866d9d78cf138c60a4b1d6` |
| `pages/bereanbible.com-index.html` | 40,433 | `283eff59d48cc3c95fc698577bb10924c79a2d0ac833185be7dd8cd67d29e9dd` |
| `license-probe/bsb_tables.tsv.first8192` | 8,192 | `b0967ec1355d8804806c5d05c0521b7dae9f1a73210a616e84fe3c18cc9f7450` |

The probe equals the first 8,192 bytes of the TSV. The HTTP header files (in `headers/` and `license-probe/`) are hashed in `download-sha256.txt`. The witness's `files` hashes the TSV and the three berean.bible pages.

### 17.2 Reading the file (tools/build_cells.py, bsbt_rows)

Any other shape stops the build with exit 2; it never guesses.
1. The file has the recorded sha256, no BOM, and CRLF line ends only (754,648 lines: the header and 754,647 rows).
2. The header row is the recorded one, 23 columns, and every row has 23 fields.
3. A VerseId (`Genesis 1:1`) opens a verse; its book must be a `bsb_label` of books.json. The 31,102 VerseIds are the addresses of the bsb verse cells, in their canonical order. The Verse column of each row is the number of its VerseId.
4. Every row with content (a field after Language other than the VerseId) has a BSB Sort greater than the last such row's: the file order is the BSB's English order (311,021 blank rows pad the verses; the one place BSB Sort decreases is a blank row).
5. A row with a word (the column `WLC / Nestle Base TR RP WH NE NA SBL`) is Hebrew, Aramaic or Greek. A Hebrew or Aramaic row has a Heb Sort (digits, 67 of them with a decimal part such as `8132.5`), Greek Sort 0, and Str Heb digits or empty, Str Grk empty; a Greek row has Heb Sort 999999, a Greek Sort, and Str Grk digits or empty, Str Heb empty. Within a verse no two rows share a sort number.
6. Measured: 443,625 rows have a word; 2,503 of them have an empty English field; one row has English and no word (Neh 7:68, a verse the Hebrew text does not have).

### 17.3 The English join: the alignment proof, English side

The rule (`english_rule` in the witness). For each verse, its rows in file order; each row gives five pieces, in this order: begQ, BSB version (the English), pnc, endQ, End text. Each piece is cleaned:
1. the begQ value `<span class=|reftext|><a href=|#|><b>1</b></a></span>` removed (116 rows: the printed number 1 of a psalm's first verse after its title; the verse cell has no such number);
2. every other HTML tag `<...>` removed, its content kept (4 English fields hold a paragraph tag; End text holds closing `</span>` and `</div>` tags);
3. the End text value `[’’]` dropped (59 rows: bracketed closing quotes, which the verse cells do not print), while begQ `[“]` (59 rows) keeps its quote mark, which the verse cells print;
4. in the English only, the whole tokens `-` (29,695 fields alone, 5 more as `( -`), `vvv` (4,849 alone, 2 more) and `. . .` (20,508 alone, 11 more, such as `. . . 40,500`) removed: the tables' marks for a word with no English of its own in that row, delimited by a space, a parenthesis or the field's ends;
5. the brackets `[ ]` (18,689 English fields) and braces `{ }` (1,270) removed, their words kept: the tables mark supplied words so, and the verse cells print the words plain;
6. runs of whitespace made one space; the spaces at an em dash (U+2014) removed; the space after `(` and the opening quotes U+201C and U+2018, and before `, . ; : ? ! )` and the closing quotes U+201D and U+2019, removed; the ends stripped; Unicode NFC.

The non-empty pieces of all the rows, joined by one space and cleaned once more, must equal the text of the bsb verse cell. Then the pieces must stand in that text one after another, with nothing or one space between two and nothing after the last: that walk gives each row's English its span, the code point offsets `[start, end]` in the verse text. Result, measured by the builder and again by the independent `texts/F3-baseline/scripts/check_links.py` (`check-links.txt`), which reads the file with Python's csv module, removes the same parts by other code and compares with all spaces ignored: **all 31,102 verses reproduce, and all 31,102 walk; none fails.** So the tables' English is the base's BSB text in every verse, including the 16 the BSB prints empty, whose rows have no English.

NFC changes no English field. It changes 143,501 word fields (Hebrew 141,094, Aramaic 2,339, Greek 68): the order of the combining marks, as section 12.3 records for the WLC.

### 17.4 The word lineup: the alignment proof, word side

The rule (`alignment_rule` in the witness). In a verse whose English reproduces, the rows that have a word, ordered by Heb Sort (Hebrew and Aramaic rows, compared as decimal numbers) or Greek Sort (Greek rows), must be exactly as many as the word cells whose `address` is the verse's (oshb-morph in the Old Testament, morphgnt in the New, in file order), and the n-th row must line up with the n-th word cell: their surface forms are equal, or their Strong's numbers are.
- Surface, Hebrew: NFC; the sof pasuq U+05C3 and anything after it removed (the tables append the section marks pe and samekh to the last word, `עָלָֽיו׃פ`); the OSHB's divider `/`, the maqaf U+05BE, the paseq U+05C0 and spaces removed; the cantillation accents U+0591 to U+05AF removed (the points kept).
- Surface, Greek: the MorphGNT `word` field and the tables' word, each in NFC; U+2019 read as U+02BC (the elision mark, section 15.2); every character that is not a letter, a digit or U+02BC removed (punctuation and the SBLGNT sigla); the grave read as the acute; letter case folded.
- Strong's, Hebrew: the tables' Str Heb equals the digits of a numbered part of the OSHB lemma (section 16.5).
- Strong's, Greek: the tables' Str Grk equals the number of the one Strong's Greek lexicon cell whose lemma equals the MorphGNT lemma after run F2's spelling rule (NFC, then the doubled rho with breathings read as plain rho rho; section 16.6), recomputed in the builder from the lexicon cells. The later rules of the link view (17.7: the iota subscript, the tables' pairing) are not used here, so that no cell depends on a view, and the evidence those rules rest on (these link cells) was not made with them.

How each normalization was chosen (`texts/F3-baseline/survey-6.txt`, `scripts/survey6.py`): with plain NFC, surface or Strong's lines up OT 22,936 and NT 7,129 verses. Removing the Hebrew cantillation accents adds 93 OT verses (the tables write the accent pashta U+0599 on two syllables of some words where the OSHB writes qadma U+05A8 on the first, `לָ֙נוּ֙` against `לָ֨/נוּ֙`, and some of these words have no Strong's number in the tables). Folding the Greek case adds 165 NT verses (the tables capitalize words the SBLGNT writes in lower case: `Ἐλθέτω` against `ἐλθέτω` in Matt 6:10, `Βαπτιστοῦ` against `βαπτιστοῦ`). Reading the grave as the acute adds 4 more. Matching a Ketiv word cell against the Qere of its qere cell was tried too and adds no verse, so it is not used. At a fixed place of the same verse these marks are read as not telling two words apart; that reading is what the three rules rest on, and the counts above are what each one adds.

Result, measured by the builder (`--report` check 9) and again by `check_links.py`:

| | BSB verses | with link cells | link cells | with an English span | without link cells |
|---|---|---|---|---|---|
| Old Testament | 23,145 | 23,029 | 303,976 | 268,727 | 116 |
| New Testament | 7,957 | 7,298 | 125,527 | 105,609 | 659 |
| all | 31,102 | 30,327 | 429,503 | 374,336 | 775 |

Pairs by how they agree: Old Testament both surface and Strong's 293,983, surface only 8,631, Strong's only 1,362; New Testament both 120,407, surface only 4,892, Strong's only 228. Every word cell of a linked verse is named by exactly one link cell. The 775 verses without link cells, each listed in the witness's `verses_without_links` with its reason:
- 69 where no word cell has the address: Job 6 (30 verses, which the verse map leaves unmapped), Ps 13:5 and 13:6 and Isa 63:19 and 64:1 (a Hebrew verse the BSB divides, whose words have no single English address); the 30 Greek verses without word cells (section 15.2); and Acts 19:41, Rom 16:25 to 27 and 2 Cor 13:14, which the SBLGNT numbers otherwise.
- 16 with no word on either side: the 15 New Testament verses the BSB prints empty, and Neh 7:68.
- 425 where the counts differ (OT 15, NT 410): the tables give more or fewer words than the word cells. The tables' Greek column is not the SBLGNT (its header names a Nestle base with marks for other editions), so differences in the New Testament were to be expected; Rom 16:24, which the BSB prints empty and the SBLGNT does not, is one of them. In the Old Testament, 3 of the 15 verses have a Ketiv word cell. The verses were not examined one by one.
- 265 where a pair differs (OT 66, NT 199): at 63 of the 66 Old Testament verses the word cell is a Ketiv where the tables give the Qere; in the New Testament the word order or a word differs between the two Greek texts (Mark 1:41 `σπλαγχνισθεὶς` against `ὀργισθεὶς`), or a spelling neither rule reads as the same (`ἔξεστιν` against `ἔξεστι`).
Which reading is right is not decided; where the tables and the word cells disagree, no link is made.

### 17.5 The link cell: texts/cells/links-bsb-tables.jsonl

429,503 cells (180,147,149 bytes), one per row with a word in a linked verse, in the order of the rows (canonical verse order, then BSB Sort). Laid out like the other `.jsonl` files (section 1).

| Field | Value |
|---|---|
| `kind` | `"link"` |
| `witness` | `"bsb-tables"` |
| `scope` | `"public"`, as a field: the cells are new, so a scope field changes no existing id (PROTOCOL.md section 4) |
| `address` | the BSB verse address (`John.3.16`) |
| `bsb_sort` | the row's BSB Sort, as given (a number), so the row can be found in the file |
| `english` | the BSB version field as given (NFC), with its spaces and the tables' marks (`" loved "`, `" - "`, `" vvv "`, `" [His] "`) |
| `span` | `[start, end]`: where the row's English stands in the text of the bsb verse cell, as code point offsets, by 17.3; null when the row has no English text of its own (a mark only, or an empty field: 55,167 cells) |
| `word` | the id of the word cell the row's word lines up with (17.4) |
| `source_word` | the tables' word as given (NFC), so the pairing can be checked by eye |
| `strongs` | the tables' number with `H` (Str Heb) or `G` (Str Grk) before it, null when the column is empty |
| `label` | always `"imported judgment: the BSB translators' word alignment, not a claim of the text"` |
| `id` | by the id rule (section 3) |

One cell per row, never per phrase. Where the tables set one English phrase against several words, the phrase stands in one row and the other words' rows carry a mark (`vvv` before it, `. . .` after it, from what the rows show: John 3:16 has `μὴ` "vvv" then `ἀπόληται` "shall not perish"); the files on disk do not say what each mark means, so the cells keep the mark as given and the code merges nothing. So `word` names one word cell; a phrase that renders several words is found by reading the neighbouring rows.

Test vector. The cell for "loved" in John 3:16 without its id has these canonical bytes:

```
{"address":"John.3.16","bsb_sort":617547,"english":" loved ","kind":"link","label":"imported judgment: the BSB translators' word alignment, not a claim of the text","scope":"public","source_word":"ἠγάπησεν","span":[11,16],"strongs":"G25","witness":"bsb-tables","word":"12cdc151e20c2224304e69218367467b40a665c971450fdf666a073e0a1e18ac"}
```

Its SHA-256, and so the id, is `2ffde7d99759353f6aeb5e0a3a70dd176726063b30afe187e6844119c59521cf`. The word cell it names is MorphGNT's John 3:16 word 3, `ἠγάπησεν`, lemma `ἀγαπάω`.

### 17.6 The witness and the ledger

`witness-bsb-tables.json` (117,548 bytes): the fields of section 6 (no `verse_count`), plus `scope` (public), `license` (`public domain (the Berean Bible texts, dedicated April 30, 2023)`), `license_text` (the sentences of 17.1), `license_note`, `attribution` (the terms page's notice, then the file and the change), `source_note`, `fetch_note`, `english_rule` (17.3), `alignment_rule` (17.4), `row_count` (754,647), `link_count` (429,503), `root` (section 7, over the link ids in file order), `verses_with_links` (30,327), `verses_without_links` (the 775 of 17.4, each `{address, why}`) and `checked_against`: the ids of the bsb, oshb-morph, morphgnt and strongs-greek witnesses whose cells the proof used. If any of them changes, the bsb-tables witness's id changes too, and the next build records it as a spend and a produce. The witness carries a scope field, as its cells do, so gate check 9 places them by that field and its scope rule needed no change (texts/GATE.md).

The witness is new, so the build appended one produce line by the `--reason` mechanism of section 8; the build without `--reason` stopped with exit 2 and wrote nothing (`texts/F3-baseline/build-links-no-reason.txt`, `cells-before-links.sha256`; only `ledger.jsonl` changed among the older cell files):

```
{"cell":"75f1b72ddfa2f0d2acfb2a75102779abf0c455c6e900c6046362d01180c26b0a","op":"produce","reason":"run F3: BSB word links"}
```

Before it, follow-up a (17.7) spent and produced the strongs-hebrew witness. The ledger has 20 lines. `--verify` recomputes the link cells from the download (after the sha256 check) and names a differing line by its address and BSB Sort. `--report` check 9 prints the counts of 17.4.

Values at run F3 (2026-11-09):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt, strongs-greek | unchanged (sections 13.3, 14.5, 15.5, 16.4) | unchanged | unchanged |
| strongs-hebrew | 8,674 lexicon cells | `a4a5777fa167d7ab2859c68139c1a015f3bae555b565e031000b69bdc1c32f85` | `d162b6b5249d89621320578a327faaaef39a722cc5e2ba76ed6b94c1b2c17b53` |
| bsb-tables | 429,503 link cells | `f2cece569c4726db99a443c274b960f6d326942b9301f93f3d4ca1ef293376f5` | `75f1b72ddfa2f0d2acfb2a75102779abf0c455c6e900c6046362d01180c26b0a` |

### 17.7 The three follow-ups of run F2

**a. The lexicon label's year.** Run F2's label said 1890 for both dictionaries; the Hebrew file's own comment gives 1894 (line 5, ` * 1894`) and the Greek file's 1890 (line 7). Since run F3 each label carries the year its own file states, and the builder checks that line on every build (`STRONGS[key]["year_line"]`). The Greek cells did not change. All 8,674 Hebrew cells did, so the strongs-hebrew witness was spent and produced (the build without `--reason` stopped with exit 2 and wrote nothing, `texts/F3-baseline/build-1a-no-reason.txt`):

```
{"cell":"5532b05484187710df52800f122e060bcfc20bce0308baa0d5d7efaf2d8d43bc","op":"spend","reason":"run F3: lexicon label year"}
{"cell":"d162b6b5249d89621320578a327faaaef39a722cc5e2ba76ed6b94c1b2c17b53","op":"produce","reason":"run F3: lexicon label year"}
```

The spent witness is kept in `spent/`. Only `witness-strongs-hebrew.json`, `lexicon-strongs-hebrew.jsonl` and `ledger.jsonl` changed (`cells-before-1a.sha256`). No view names a Hebrew lexicon cell id, so the six graph views did not change.

**c. The iota subscript** (decided before b, since b depends on it). Run F2 measured that dropping the subscript as well would link 22 more lemmas and left the decision open. The evidence (`texts/F3-baseline/survey-7.txt`, `scripts/survey7.py`): with U+0345 dropped after NFD, no lemma linked by run F2's rule loses or changes its entry (0), and none becomes ambiguous (0). For 19 of the 22 newly linked lemmas, the link cells give their words that very entry's number every time the tables give a number (`ἀποθνῄσκω` G599 90 of 90 cells, `σῴζω` G4982 99 of 99, `Ἡρῴδης` G2264 41 of 41); the other 3 (`ζῳοποιέω`, `ζῳογονέω`, `ἐπαναμιμνῄσκω`) stand in no linked verse, so there is no evidence either way. So no pair changes meaning by any evidence on disk, and the condition (no pair lost or made ambiguous) holds. Applied: the link view's spelling rule now also drops the iota subscript (`LINK_IOTA` in tools/build_graph.py; texts/HYPERGRAPH.md section 16). 13 already linked lemmas change only in their `key` (a subscript both spellings had).

**b. Spelling variants** (`Δαυίδ` against `Δαβίδ`). Two rules were allowed, each needing source evidence.
- (i) The Strong's entry itself lists the variant spelling: links 0 lemmas. Measured: outside its cross references (`from G935 (βασιλεύς)`), no derivation, definition or KJV definition of the Greek edition holds a Greek word at all; the only Greek outside them is the headword, and the 4 matches with an unlinked lemma are words of three headwords that are not one plain word (G1536 `εἴ τις`, G697 `Ἄρειος Πάγος`, G4458 `-πώς`), not variant spellings.
- (ii) The BSB tables pair the MorphGNT word with that Strong's number: a lemma that no entry matches by spelling is linked to entry N when every link cell that names one of its words gives N (none gives another number, none gives none), and N is a lexicon cell. Links 531 lemmas, 2,384 words (`οἶδα` G1492 274 of 274 cells, `οὕτω(ς)` G3779 194, `Δαυίδ` G1138 52, `Μωϋσῆς` G3475 68, `Ἰερουσαλήμ` G2419 65). It is applied in the link view (rule `bsb-tables`), not in any cell.
- Left unlinked: 51 lemmas, 670 words. 48 have no word in a linked verse (`Βαρναβᾶς` 27 words: its verses do not line up); 3 are given several numbers by the tables (`τις` G5100 475 cells and G5101 2; `λοιπός` G3062 35, G3063 13, G3064 2; `Λευί` G3017 5, G3018 2), so no one number is the tables' and none is chosen.
- The 7 ambiguous lemmas (16.6) stay as they were; their `bsb_tables` field shows what the tables give them.
- Found on the way, and left as it is: for 50 lemmas linked by spelling, the tables also give other numbers (`λέγω` G3004 1,093 cells, G2036 968, G2046 90; `ἐσθίω` G2068 56, G5315 83: the tables give G2036, Strong's `ἔπω`, and G5315, Strong's `φάγω`, to words MorphGNT lemmatizes under `λέγω` and `ἐσθίω`), and for a few the tables give only another number (`Ζηλωτής` linked to G2208, tables G2207; `ἴδε` G2396, tables G2400; `πλατύς` G4116, tables G4113). The spelling link says only that two strings are equal (16.9); the `bsb_tables` field of each node now shows where the translators' tables differ.

Counts after run F3 (the view, texts/HYPERGRAPH.md section 16): linked 5,392 lemmas (136,481 words: spelling 4,861 lemmas and 134,097 words, bsb-tables 531 and 2,384), ambiguous 7 (55 words), unlinked 51 (670 words).

### 17.8 The tools

- `python -I -B tools/verse.py interlinear <book> <ref> [...]` prints, for each verse, its BSB line, then one `[I]` line per link cell in the BSB's English order: the English span as it stands in the verse, then the word cell (Greek: MorphGNT's text; Hebrew: the OSHB's, with `/`), its place (`word 3`, or `Hebrew 51:2, word 9` where the Hebrew numbering differs), and the Strong's number as the tables give it. A row with no English of its own prints `(no English in this row; the tables give "-")`. A verse without link cells prints its reason. The last lines give the attributions. `verse.py interlinear --help` gives the usage.
- `python -B tools/query.py english <word or phrase> <address>` prints every link cell of the verse whose span holds the word (whole words, case ignored), with the word cell (text, lemma, morphology, place), the tables' Strong's number, both ids and the label. Like `strongs`, it reads cells (the link cells, the bsb verse cell, the word cells). It is read before the argument parser, so every older invocation prints what it printed.
- `verse.py words` prints, after a Greek number linked by the tables' pairing, `(by the BSB tables' pairing)`; `verse.py strongs` and `query.py strongs` name such lemmas. Every older invocation of either tool prints what it printed, except where run F3 changed what it reports: the Hebrew lexicon label and cell ids (17.7 a), the newly linked lemmas, the count of unlinked ones and the view's root (17.7 b and c), one sentence in the help of `words`, `strongs` (verse.py) and `strongs` (query.py), and the new commands (`texts/F3-baseline/regress-final.txt`).

### 17.9 Checks of run F3

Outputs in `texts/F3-baseline/`:
- the license read and recorded before the download (`texts/F3-progress.md`, step 2; `pages/` and `license-probe/` in the download); every file hashed (`download-sha256.txt`);
- the surveys that chose the rules (`survey-1.txt` to `survey-7.txt`);
- builds without `--reason`: exit 2, nothing written; builds with them: the lines above, every other cell file byte for byte as before (`build-1a*.txt`, `build-links*.txt`, `cells-before-*.sha256`); `--verify` match (`verify-cells-*.txt`); `--report` (`report-cells-*.txt`);
- `check-links.txt` (`scripts/check_links.py`, independent of the builder): the English of all 31,102 verses, the 429,503 cells against their rows and spans, the lineup of the 30,327 linked verses, and the list of the other 775;
- the link view: the strip check against run F2's view (`view-strip-check.txt`), two builds byte-identical, `--verify` match, the five other views byte for byte as before (`graph-build*.txt`, `verify-graph-*.txt`, `graphs-before.sha256`);
- `verse.py` and `query.py` regression against `before/` (`regress-*.txt`);
- the gate on theme 1 (`gate-*.txt`), and the final state: `after/` and `compare.txt`.

### 17.10 What the link cells do not prove

- That an English word translates its word well, or at all in the sense a reader may take: a link cell records the BSB translators' alignment as their tables give it. The label says so.
- That a mark (`-`, `vvv`, `. . .`) means what its use suggests: the tables do not explain their marks on disk.
- That the tables' Strong's number is right, or the same number another source would give (17.7 b lists where it differs from the spelling links).
- That the BSB's Greek and the SBLGNT agree where no link is made: the 425 and 265 verses of 17.4 are left out, not settled.
- That the download is what the publisher serves on another day: the file is pinned by its sha256 as fetched on 2026-11-10 (UTC), Last-Modified 2026-10-27.
- That the dedication to the public domain covers the tables in the publisher's own view: it is the reading of 17.1.

## 18. Run C: the Septuagint (witness lxx-first1kgreek), lxx_address, and its map to English

In one line: each verse of Swete's Septuagint, as the First1KGreek project digitized it, is now a cell named by its hash. Each cell keeps the LXX's own numbering, and names the English verse it belongs to only where a stated check places it there.

Made by run C (2026-11-10; PROTOCOL.md section 9, run C; MECHANIZATION-PLAN.md, (c)). Working notes: `texts/C-progress.md` and `texts/C-baseline/` (scripts in `texts/C-baseline/scripts/`); the survey of sources is `texts/C-sources.md`. These earlier statements are now out of date, and this section replaces them: section 1's file table does not list `verses-lxx-first1kgreek.jsonl` and `witness-lxx-first1kgreek.json`; the witness order given in sections 8, 12.6, 14 and 15.5 now ends with lxx-first1kgreek, after bsb-tables.

### 18.1 The source and its license

- Nineteen sources were surveyed before anything was downloaded (`texts/C-sources.md`; every license page, README and file header quoted there is saved in `texts/C-baseline/survey/`). One passes the brief's rule, that the digital files themselves carry an open license: First1KGreek's Septuaginta, `data/tlg0527` of https://github.com/OpenGreekAndLatin/First1KGreek (Open Greek and Latin, University of Leipzig). Each of its files says in its TEI header: "Available under a Creative Commons Attribution-ShareAlike 4.0 International License", with the licence target https://creativecommons.org/licenses/by-sa/4.0/. The repository's `license.md` is the CC BY-SA 4.0 legal text. Rahlfs 1935 by way of CATSS/CCAT, and everything built on it, is non-commercial with access controls; Rahlfs-Hanhart is under the publisher's copyright.
- The edition: H. B. Swete, *The Old Testament in Greek according to the Septuagint*, Cambridge University Press. The files name the printings they come from: volume 1 dated 1901, volume 2 dated 1896, volume 3 dated 1905, each from a scan at the Internet Archive. That is not the 1909 printing MECHANIZATION-PLAN.md names. Each header names Digital Divide Data as having "Corrected and encoded the text".
- **ShareAlike.** Every file built from these files that copies their text carries CC BY-SA 4.0: `verses-lxx-first1kgreek.jsonl` and `witness-lxx-first1kgreek.json`. A published file that joins them with other material must be offered under CC BY-SA 4.0 too. The witness carries the attribution line (18.6).
- Scope. The witness has the field `scope` public, as the word witnesses do (15.5), since PROTOCOL.md section 4 does not yet list this source. That placement is run C's reading of the license, for the session to confirm. Its verse cells carry no scope field and take the witness's (gate check 9).
- The download went into the new, empty folder `texts/_raw/lxx-first1kgreek/`, treated as untrusted data (scripts kept outside it, Python with -I, paths as arguments), by `texts/C-baseline/scripts/download.py`, from 2026-11-10T06:18:59Z to 06:19:16Z, at commit `ed91552c52530c8f5a3ddf2dd767e899372a804c` (2026-10-27T18:24:02Z, "Merge pull request #2892 from OpenGreekAndLatin/lcerrato-patch-27"). It holds: from the GitHub API, the commit (`api-commit.json`) and the tree of `data/tlg0527` at that commit (`api-tree-tlg0527.json`); from raw.githubusercontent.com at the commit, `license.md`, `README.md`, `.zenodo.json` (saved as `zenodo.json`), every `__cts__.xml` under `data/tlg0527` (57) and the 55 Swete text files; the HTTP headers of each in `headers/`. All 112 files equal the git blob ids and sizes the tree gives (`texts/C-baseline/download-check.txt`, which also lists each file's sha256), and every build checks the 55 text files against the tree again.
- The earlier, empty clone `texts/_raw/lxx-swete/` (nathans/lxx-swete, itself derived from this source) was not touched.

### 18.2 Reading the files (tools/build_cells.py, lxx_rows)

Which files. One per Swete work, 55 in all; the witness's `works` lists each with its key, TLG URN, file, Greek title and English counterpart. Each is `tlg<n>/tlg0527.tlg<n>.1st1K-grc1.xml`, except Sirach, whose Swete text is `1st1K-grc2`: its `1st1K-grc1` file is J. H. A. Hart's *Ecclesiasticus* (1909). Ottley's *Book of Isaiah* (1904), the other tlg048 files, is not used. Every build checks each file's license statement and target, and that its sourceDesc names Swete as editor (42 files write "Henry Barclay Swete D.D.", 13 "Henry Barclay Swete"). **Ecclesiastes has no text file at this commit** (`tlg030/` holds only its catalog entry), so it has no cells.

The rule (`extraction_rule` in the witness). One cell per verse div (a div with subtype verse) of the file's edition div, in document order. Its text is every text node inside the div, in document order, leaving out note elements (the footnote apparatus and the margin sigla), head elements (headings) and any verse div nested in it. Every run of whitespace (Python's `str.split`, so the 293 no-break spaces too) becomes one space, the ends are stripped, and then the verse rule of section 4 applies (NFC). Text inside every other element is kept as given, the 6 `del` elements included (for example Jonah 2:1, where the word the encoder marked deleted, Ἰωνᾶν, is needed by the sentence). The milestone elements, Swete's margin numbers (verse numbers only, with no chapter, at about 236 places where the division differs; which numbering they follow is not stated on disk), are empty and add nothing.

What the files hold, measured (`texts/C-baseline/inventory-1.txt`, `inventory-2.txt`, `outside-1.txt`): 1,136 chapter divs and 29,250 verse divs. The Letter of Jeremiah's 72 verse divs stand in the edition div with no chapter, so its chapter is written 1. Five verse divs stand inside another (Psalm 129:4 to 8 inside 129:3); each is its own cell, after its parent, and the build checks that the parent has no text after them. No verse number repeats within a chapter.

Text numbered by no verse. 122 runs of text stand outside every verse div, notes and headings left out. 120 stand in a chapter before its first verse div: titles (80 in the Psalms, 17 in the Psalms of Solomon, 12 in the Odes), all of Ode 14 (which has no verse divs), the six oracle headings of Isaiah (15, 17, 19, 21, 22, 23, as "Τὸ ῥῆμα τὸ κατὰ τῆς Μωαβείτιδος"), the preface of Lamentations, the heading of Obadiah, and two lines that belong to the chapter before (Job 16 opens with the end of 15:35; Song 7 with the end of 6:12). One stands in the Letter of Jeremiah before its first verse (its heading), and one before the first chapter of Sirach (the translator's prologue). Each run is one cell with verse 0; Sirach's prologue has chapter 0 too, and the Letter of Jeremiah's heading chapter 1. **0 is this base's label, never the source's**: the build checks that every chapter and verse n is a non-empty label with no whitespace or dot, and none is 0. Text anywhere else outside a verse div would stop the build; there is none.

`lxx_address` is `<key>.<chapter n>.<verse n>`, with the n attributes exactly as the file gives them. So it keeps lettered verses (`3Kgdms.2.35a`, 242 cells), chapter labels (`Esth.prologue.1`, `Odes.iva.1`), and the source's own slips (`Esth.4.1a1` between 10a and 12a; `3Kgdms.2.35I` beside 35i). The keys are run C's labels, chosen to be readable (`Gen`, `1Kgdms`, `2Esd`, `Ps`, `PsSol`, `DanOG` for the Old Greek and `DanTh` for Theodotion); the source's own work id is the TLG URN beside each key in `works`. A key equal to a books.json id (`Ps`) is still in LXX numbering: `lxx_address` `Ps.22.1` is the BSB's Psalm 23:1.

### 18.3 NFC, and what the text keeps

NFC changes the text of 11,971 cells, by canonical equivalents only: the oxia accent forms become the tonos forms (U+1F71 alpha with oxia to U+03AC, and the same for epsilon, eta, iota, omicron, upsilon and omega), U+0387 GREEK ANO TELEIA becomes U+00B7 MIDDLE DOT (5,663 cells), U+037E GREEK QUESTION MARK becomes U+003B SEMICOLON (6 cells), and in 99 cells a letter and a separate combining mark become one character. A quotation typed with the oxia forms matches only after NFC, which `tools/locate.py` applies.

The text is the digitization's, with its errors: OCR "corrected and encoded" by a vendor, and not checked against the printed page here. For example Gen 1:11 reads κόρπιμον where 1:12 has κάρπιμον, Psalm 129:3 reads ἀνομίαςς, Daniel (Old Greek) 1:1 begins ΕΙΙΙ for ΕΠΙ, and Daniel (Theodotion) 1:1 begins with a Latin "En". Marks of the page also stand inside verse text in places: Roman chapter numbers and manuscript sigla from the margin (Gen 8:22 ends "κατα- IX"), apparatus digits, the signs § and ¶, and the hyphen of a word broken at a printed line end, whose two halves are kept as given with a space between ("ἄνθρω- πος", Gen 9:20). The witness's `noise` counts the cells that hold each kind of mark: a Latin letter 460, a digit or superscript digit 686, a hyphen-minus 332, § or ¶ 306, a square bracket 42, a control character 9. Four verse cells are empty, verse divs holding only apparatus notes (Deut 25:19, 1Kgdms 13:1, 1Kgdms 18:1, 3Kgdms 3:1). **Nothing is corrected**: a correction would be composing text, which rule 4 forbids. A reader who needs Swete's printed words checks the scan the witness names.

### 18.4 The map to English (lxx_map and the verse test)

`address` is the English (BSB) verse the LXX verse lines up with, or null. It says where the verse stands, not that the two verses hold the same words: their edges can differ (LXX Song 7:1 holds the end of the BSB's 6:13 too, and has no address for that reason, below). It comes from two steps, both computed on every build from the texts on disk; there is no map file. The chapter rule was fixed by a survey before the build (`texts/C-baseline/scripts/mapsurvey.py`, `mapsurvey-1.txt`); the verse test was added after the first build, and made stricter after the second, for the reasons below.

The chapter rule (`map_rule`). A work's English counterpart is in `works`: the same book for most, 1 to 4 Kingdoms for 1 Samuel to 2 Kings, 2 Esdras for Ezra then Nehemiah, Daniel (both versions) for Daniel, and none for the books with no Hebrew or Protestant English counterpart (1 Esdras, Judith, Tobit, 1 to 4 Maccabees, the Odes, Wisdom, Sirach, the Psalms of Solomon, Baruch, the Letter of Jeremiah, Susanna and Bel in both versions), whose cells keep `lxx_address` only. A chapter is a candidate when its n is a number and its numbered verses are exactly 1 to n in order. Its candidates are three English chapters of the counterpart: the one with the same number, one less and one more (for 2 Esdras the English chapters run Ezra 1 to 10, then Nehemiah 1 to 13). The chapter maps when exactly one of the three has n verses and passes the anchor check at both ends; LXX verse v is then English verse v of that chapter. The rule types in no offset: the Psalms' offset of one (LXX 10 is English 11, and so on) and the order of 3 Kingdoms 20 and 21 were found by the check, not supplied.

The anchor check (`anchor_check` in the witness) is run B1's (section 12.5; `tools/verse_map_anchors.py`), with Greek words for Hebrew words. A Greek word: NFD, combining marks removed, lowercased, final sigma read as sigma, cut at every character outside α to ω. An English word: a run of A to Z, lowercased unless it is two or more capitals. Training pairs: the LXX and BSB verses of the same number in every candidate chapter whose same-numbered English chapter has as many verses (14,775 pairs). Dice(g, e) = 2 co / (n(g) + n(e)) over the training pairs outside the English book being checked; an anchor is co >= 3 and Dice >= 0.3. The score of an LXX verse against an English verse is the number of its Greek words (each occurrence) with an anchor among the English verse's words. At each end of the English chapter, over its first 4 verses and again over its last 4, the LXX verses of the same numbers are scored against the English verse of their own number, the one before and the one after, each summed over the window; the end passes when the own sum is at least 1 and higher than both. The builder counts sparsely (for each Greek word, the English words of the training pairs that hold it); a run with B1's bitmask method gave the same output byte for byte (sha256 `4c6021d9...`, `texts/C-baseline/lxx-output-bitmask.sha256`) and took five times as long.

Results of the chapter rule. Of the 929 chapters of works with a counterpart, 627 map (78 of them to an English chapter of another number: 71 psalms, 3 Kingdoms 21 to 1 Kings 20, and six chapters of 2 Esdras that fall in Nehemiah), covering 15,219 verses. 302 do not: their numbered verses are not 1 to n (120), no candidate has as many verses (148), no candidate with as many verses passes at both ends (29), more than one passes (4: Exod 34 and 35, Daniel OG 8, Daniel Th 9), or the chapter n is not a number (1: Esther's prologue). Each chapter's record in the witness's `chapters` gives its candidates and the three sums at each end. Psalm 22 (LXX), the BSB's Psalm 23, is one that does not map: its first window ties (11, 17, 17). Run B2 refused to change a window after seeing Job 6 fail, and run C did not change one here.

Controls of the chapter rule (as B1's): every mapped chapter checked again shifted by one verse in each direction passes at both ends 0 times of 1,254; the other candidates with an equal count of the mapped chapters pass 0 times of 55.

The verse test. Two wrong placements were found after building, and each made the test stricter; each step can only remove an address.
- **The first build placed Malachi 4:4 to 4:6 at the wrong English verses.** The LXX has the chapter's last three verses in another order (LXX 4:4 is the BSB's 4:5, Elijah; 4:5 is 4:6; 4:6 is 4:4, the law of Moses), and the chapter passed the end check anyway (last window 18, 25, 18), because the check tests a chapter against a shift by one verse, not against a reordering inside it. Run B1 recorded the same limit for its rule b (12.8). A verse test was added: a verse kept its address unless an English verse within three of its number scored higher with it than its own (ties kept).
- **The second build still placed Exodus 20:13 to 15 wrongly.** The LXX orders those commandments adultery, steal, murder (20:13 reads "Οὐ σεῖς", the OCR's remnant of Οὐ μοιχεύσεις); the three short verses score the same against each other, and the tie kept them. A reading of the cells that hold a number in parentheses showed a second kind: Swete prints (n) where a verse of another numbering begins, so such a verse straddles two (Ezek 2:1 begins with the end of the BSB's 1:28; LXX Exod 20:14 ends "(13)").
- The test now (`map_rule`, `verse_reach` 3): **a verse keeps its address only if its text holds no number in parentheses, and its own English verse scores strictly higher with it than every other English verse within three of its number in that chapter.** A tie loses, so a verse with no anchored word at all loses too: every address that remains rests on evidence of its own.

The test was chosen by a control, not by the cases seen. In every mapped chapter of at least 6 verses the middle verses were put out of order on purpose, a swap of two and a rotation of three (Malachi's shape), and each candidate test was asked to find them (`texts/C-baseline/scripts/independent_check.py --simulate` and `--strict`; `independent-3.txt`, `independent-4.txt`). The test above finds 1,210 of 1,230 swapped verses (98.4 percent) and 1,818 of 1,845 rotated ones (98.5 percent). The second build's test found 87 and 88 percent; a narrower one (the other English verse must also score less with its own LXX verse) 65 and 69. The cost: it removes 4,692 of the 15,219 addresses of the chapter rule (14 for a printed number), in 619 chapters, many of them right. The score counts common words, so repeated wording defeats it (Gen 1:4 scores higher against Gen 1:6 than against itself), and short verses tie. Those verses lose their address, not their cell, and the chapter record lists each one with its scores (`verse_test_left_out`). A reading of 30 of the remaining addresses drawn at random (`scripts/sample.py`, seed 20261110, `reading-sample.txt`) found all 30 lined up in content; that is run C's reading, a judgment, not a check. The two earlier witnesses were spent with reasons that name Malachi and Exodus (18.6).

After both steps: 10,527 LXX verses have an English address. 10,449 of the 23,145 BSB Old Testament verses have at least one LXX verse placed at them (Daniel has two Greek versions, so a Daniel address can hold two). Ecclesiastes is the one English book with none. Lettered verses, verse 0 cells and the deuterocanonical books never have an address.

### 18.5 The verse cell

`verses-lxx-first1kgreek.jsonl`: 29,372 cells, in canonical order: the works in `works` order (Swete's order, by TLG number), then document order within each file. Laid out like the other `.jsonl` files (section 1).

| Field | Value |
|---|---|
| `kind` | `"verse"` |
| `witness` | `"lxx-first1kgreek"` |
| `lxx_address` | `<key>.<chapter n>.<verse n>`, as 18.2; unique in the witness (a repeat stops the build) |
| `address` | the English (BSB) verse the LXX verse lines up with, by the map (18.4), or `null` |
| `text` | by 18.2 and the verse rule of section 4 |
| `empty` | `true` exactly when `text` is empty (4 cells) |
| `id` | by the id rule (section 3) |

Test vector. The cell for Genesis 1:1 without its id has these canonical bytes:

```
{"address":"Gen.1.1","empty":false,"kind":"verse","lxx_address":"Gen.1.1","text":"ΕΝ ΑΡΧΗ ἐποίησεν ὁ θεὸς τὸν οὐρανὸν καὶ τὴν γῆν.","witness":"lxx-first1kgreek"}
```

Its SHA-256, and so the id, is `a8d5455f22dd5e790f9cb48378f93cede8e57f61e3d786a05c4256e4258df374`.

An address can change when the map's inputs change (the BSB verse cells, or the download), and then the cell's id changes too: the witness's `checked_against` names the bsb witness id, so a change there is a spend and a produce in the ledger, with its reason.

### 18.6 The witness and the ledger

`witness-lxx-first1kgreek.json`: the fields of section 6, plus `scope` (public), `license` (CC BY-SA 4.0), `license_text` (the header sentence), `license_note`, `attribution`, `commit`, `source_note`, `fetch_note`, `extraction_rule`, `map_rule`, `quality_note`, `works` (the 55), `anchor_check` (window 4, min_co 3, min_dice 0.3, verse_reach 3, training_pairs 14,775, and the method in words), `chapters` (one record per chapter of a work with a counterpart: its English chapter or null, its candidates with their sums, why it does not map, and the verses the verse test leaves out), `verses_mapped` (10,527), `verses_unmapped` (18,845), `noise` (18.3), `checked_against` (`{"bsb": <the bsb witness id>}`), `verse_count` (29,372) and `root` (section 7, over the verse ids in canonical order). `files`: the 55 TEI files, `api-commit.json`, `api-tree-tlg0527.json`, `license.md`, `zenodo.json` and `README.md`.

The attribution line, which CC BY-SA 4.0 requires to travel with the text: "Henry Barclay Swete, ed., The Old Testament in Greek according to the Septuagint (Cambridge University Press; the volumes digitized: vol. 1, 1901; vol. 2, 1896; vol. 3, 1905). Digital text: First1KGreek (the First Thousand Years of Greek project), Open Greek and Latin, University of Leipzig, corrected and encoded by Digital Divide Data, https://github.com/OpenGreekAndLatin/First1KGreek (data/tlg0527), commit ed91552c52530c8f5a3ddf2dd767e899372a804c, DOI 10.5281/zenodo.596723, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Changes made here: the verse text is extracted from the TEI files (notes and headings left out, whitespace runs made one space, Unicode NFC), and an English (BSB) verse address is added where a stated check places one."

The ledger. The build without `--reason` stopped with exit 2 and wrote nothing (`texts/C-baseline/build-no-reason.txt`). The first build appended one line; each corrective build (18.4) spent the witness before it and produced the next, keeping the spent cells as `spent/a924dcb7d83be91b728399d35b45ae0ee5e870cbf5c8613601404406acf57b2a.json` and `spent/fa7c405a68f03dd10b1ce4bf3f579f4901dccc7e4e7d4b5dfbb358cafce94ab9.json`:

```
{"cell":"a924dcb7d83be91b728399d35b45ae0ee5e870cbf5c8613601404406acf57b2a","op":"produce","reason":"run C: Septuagint"}
{"cell":"a924dcb7d83be91b728399d35b45ae0ee5e870cbf5c8613601404406acf57b2a","op":"spend","reason":"run C: verse test added, after the first build placed Malachi 4:4 to 4:6 (in another order in the LXX) at the wrong English verses"}
{"cell":"fa7c405a68f03dd10b1ce4bf3f579f4901dccc7e4e7d4b5dfbb358cafce94ab9","op":"produce","reason":"run C: verse test added, after the first build placed Malachi 4:4 to 4:6 (in another order in the LXX) at the wrong English verses"}
{"cell":"fa7c405a68f03dd10b1ce4bf3f579f4901dccc7e4e7d4b5dfbb358cafce94ab9","op":"spend","reason":"run C: stricter verse test (a tie loses; a verse holding a printed verse number loses), after Exodus 20:13 to 15 (in another order in the LXX) were found placed wrongly; map_rule says lines up with, not holds"}
{"cell":"c0fb4d30c91de739f97cdb30a9bd6baa2d2ea0502102b7e716ad61fa9d829a39","op":"produce","reason":"run C: stricter verse test (a tie loses; a verse holding a printed verse number loses), after Exodus 20:13 to 15 (in another order in the LXX) were found placed wrongly; map_rule says lines up with, not holds"}
```

The ledger has 25 lines. The spent witnesses' verse cells are no longer on disk, but they recompute (`texts/C-baseline/scripts/spent_root.py`, `spent-root.txt`): the builder with `LXX_VERSE_REACH` set to 0 and no printed-number rule gives 29,372 cells, 15,219 with an address, whose root equals the first witness's, `ffb492f3...`; the same cells with the 1,488 addresses of the second build's test set to null (`texts/C-baseline/verse-test-K3.txt`) give the second witness's root, `eccac528...`. `--verify` recomputes the cells from the download and the BSB cells and names a differing line by its LXX address. `--report` check 10 prints the counts of 18.7.

Values at run C (2026-11-10):

| Witness | count | root | witness id |
|---|---|---|---|
| bsb, sblgnt, sblgnt-apparatus, wlc, openbible-xref, oshb-morph, morphgnt, strongs-hebrew, strongs-greek, bsb-tables | unchanged | unchanged | unchanged |
| lxx-first1kgreek | 29,372 verse cells | `48fbdc2169f1abf8cab11c199718de971aab35bc131dbd260009340410a35923` | `c0fb4d30c91de739f97cdb30a9bd6baa2d2ea0502102b7e716ad61fa9d829a39` |

### 18.7 Counts

Verse cells per work: numbered verses, lettered ones, verse 0 cells, and how many have an English address (`texts/C-baseline/counts.md`, made by `texts/C-baseline/scripts/counts.py` from the cells).

| Work | English | Cells | Numbered | Lettered | Verse 0 | With an English address | Without |
|---|---|---|---|---|---|---|---|
| Gen | Gen | 1,523 | 1,523 | 0 | 0 | 874 | 649 |
| Exod | Exod | 1,160 | 1,160 | 0 | 0 | 549 | 611 |
| Lev | Lev | 858 | 858 | 0 | 0 | 435 | 423 |
| Num | Num | 1,285 | 1,285 | 0 | 0 | 693 | 592 |
| Deut | Deut | 948 | 948 | 0 | 0 | 567 | 381 |
| Josh | Josh | 661 | 651 | 10 | 0 | 277 | 384 |
| Judg | Judg | 618 | 618 | 0 | 0 | 475 | 143 |
| Ruth | Ruth | 85 | 85 | 0 | 0 | 62 | 23 |
| 1Kgdms | 1Sam | 769 | 769 | 0 | 0 | 343 | 426 |
| 2Kgdms | 2Sam | 695 | 693 | 2 | 0 | 483 | 212 |
| 3Kgdms | 1Kgs | 830 | 772 | 58 | 0 | 268 | 562 |
| 4Kgdms | 2Kgs | 721 | 717 | 4 | 0 | 533 | 188 |
| 1Chr | 1Chr | 922 | 922 | 0 | 0 | 390 | 532 |
| 2Chr | 2Chr | 827 | 815 | 12 | 0 | 535 | 292 |
| 1Esd | none | 430 | 430 | 0 | 0 | 0 | 430 |
| 2Esd | Ezra + Neh | 649 | 649 | 0 | 0 | 176 | 473 |
| Esth | Esth | 266 | 186 | 80 | 0 | 45 | 221 |
| Jdt | none | 339 | 339 | 0 | 0 | 0 | 339 |
| Tob | none | 243 | 243 | 0 | 0 | 0 | 243 |
| 1Macc | none | 921 | 921 | 0 | 0 | 0 | 921 |
| 2Macc | none | 553 | 553 | 0 | 0 | 0 | 553 |
| 3Macc | none | 227 | 227 | 0 | 0 | 0 | 227 |
| 4Macc | none | 481 | 480 | 1 | 0 | 0 | 481 |
| Ps | Ps | 2,594 | 2,514 | 0 | 80 | 741 | 1,853 |
| Odes | none | 241 | 228 | 0 | 13 | 0 | 241 |
| Prov | Prov | 928 | 890 | 38 | 0 | 113 | 815 |
| Song | Song | 117 | 116 | 0 | 1 | 48 | 69 |
| Job | Job | 1,078 | 1,065 | 12 | 1 | 263 | 815 |
| Wis | none | 424 | 424 | 0 | 0 | 0 | 424 |
| Sir | none | 1,370 | 1,361 | 8 | 1 | 0 | 1,370 |
| PsSol | none | 349 | 332 | 0 | 17 | 0 | 349 |
| Hos | Hos | 197 | 197 | 0 | 0 | 131 | 66 |
| Amos | Amos | 146 | 146 | 0 | 0 | 110 | 36 |
| Mic | Mic | 105 | 105 | 0 | 0 | 85 | 20 |
| Joel | Joel | 73 | 73 | 0 | 0 | 60 | 13 |
| Obad | Obad | 22 | 21 | 0 | 1 | 18 | 4 |
| Jonah | Jonah | 48 | 48 | 0 | 0 | 12 | 36 |
| Nah | Nah | 48 | 48 | 0 | 0 | 23 | 25 |
| Hab | Hab | 56 | 56 | 0 | 0 | 38 | 18 |
| Zeph | Zeph | 51 | 51 | 0 | 0 | 13 | 38 |
| Hag | Hag | 37 | 37 | 0 | 0 | 21 | 16 |
| Zech | Zech | 210 | 210 | 0 | 0 | 138 | 72 |
| Mal | Mal | 55 | 55 | 0 | 0 | 42 | 13 |
| Isa | Isa | 1,283 | 1,276 | 1 | 6 | 664 | 619 |
| Jer | Jer | 1,293 | 1,290 | 3 | 0 | 295 | 998 |
| Bar | none | 141 | 141 | 0 | 0 | 0 | 141 |
| Lam | Lam | 151 | 150 | 0 | 1 | 68 | 83 |
| EpJer | none | 73 | 72 | 0 | 1 | 0 | 73 |
| Ezek | Ezek | 1,262 | 1,261 | 1 | 0 | 646 | 616 |
| SusOG | none | 46 | 42 | 4 | 0 | 0 | 46 |
| SusTh | none | 64 | 64 | 0 | 0 | 0 | 64 |
| DanOG | Dan | 416 | 408 | 8 | 0 | 129 | 287 |
| DanTh | Dan | 412 | 412 | 0 | 0 | 164 | 248 |
| BelOG | none | 35 | 35 | 0 | 0 | 0 | 35 |
| BelTh | none | 36 | 36 | 0 | 0 | 0 | 36 |
| all 55 | | 29,372 | 29,008 | 242 | 122 | 10,527 | 18,845 |

Every chapter that does not map, and every verse the verse test leaves out, is listed with its reason in the witness's `chapters`; `tools/verse.py` names them where it places nothing (18.8).

### 18.8 The tools and the views

- `python -I -B tools/verse.py <passage> --lxx`: an Old Testament passage also prints `[L]` lines, the LXX verses the map places at each BSB verse, each under the LXX's own address (with `--bsb` the `[L]` and `[B]` lines only; with `--greek` the `[H]` and `[L]` lines only). Before an LXX verse 1, the text its chapter has before verse 1 (its verse 0 cell, a psalm title) is printed with a label, since the BSB prints a psalm's title inside its verse 1; it keeps no address. Where nothing is placed at a BSB verse, the line says so and why: the LXX verse of that number the verse test left out, with its scores, or the unmapped LXX chapters that had that chapter as a candidate (BSB Psalm 23:1 names LXX Ps 22; Exodus 20:13 names the verse test). A New Testament passage prints as without the flag, after a note.
- `python -I -B tools/verse.py lxx <work> <chapter[:verse[-verse]]>`: the LXX in its own numbering, any work, each line with its English address or "no English address" (`verse.py lxx Ps 22:1`; `lxx 3Kgdms 2:35a-35c`; `lxx Sir 0:0`, the prologue); `verse.py lxx books`; `verse.py lxx --help`. Both print the attribution line. `verse.py --help` is unchanged on purpose: every invocation that existed before prints what it printed (143 cases, byte for byte).
- `tools/build_graph.py`: "lxx-first1kgreek" is added to `WITNESS_KEYS`, which must name every live witness. The LXX verse cells are not graph nodes, and every graph file and view is byte for byte as before (`--verify` match). Making them nodes is left for a later run.
- `tools/gate.py` is unchanged. Check 1 now also verifies the LXX cells; check 9 reads the new witness's scope field and gives its verse cells that scope.

### 18.9 Checks of run C

Outputs in `texts/C-baseline/`:
- the survey of sources and licenses, read before the download (`texts/C-sources.md`, `survey/`); the download checked against the commit's blob ids (`download-check.txt`);
- the survey that fixed the rules (`inventory-*.txt`, `outside-1.txt`, `proto-1.txt`, `mapsurvey-1.txt`);
- builds: without `--reason`, exit 2 and nothing written; the first build and the two corrective builds (`build-1.txt` to `build-3.txt`); every older cell file byte for byte as before; `--verify` match (`verify-cells-*.txt`); `--report` (`report-*.txt`); the spent cells recomputed (`spent-root.txt`); the builder's sparse lexicon against B1's bitmask method, same output (`lxx-output-bitmask.sha256`);
- `independent_check.py` (its own TEI walk, and the anchor check through `tools/verse_map_anchors.py` itself): all 29,372 texts equal the cells; the chapter rule then the verse test give exactly the cells' 10,527 addresses; the controls; the simulations (`independent-*.txt`); the reading sample (`reading-sample.txt`);
- `build_graph.py --verify` match, graph roots as before (`verify-graph-*.txt`);
- `verse.py` and `query.py` regression against `before/` (`regress-*.txt`), spot prints (`spot/`);
- two builds byte-identical, the gate on theme 1, and the final state (`after/`, `compare.txt`).

### 18.10 What the LXX cells and the map do not prove

- That the text is Swete's printed text: it is the digitization's, with the OCR errors and page marks of 18.3, kept as given.
- That this commit is what First1KGreek serves on another day: the files are the blobs of one commit, as GitHub served them on 2026-11-10.
- That an address is right in every case. The chapter rule rests on the two ends of a chapter, and the verse test found 98 in 100 of the reorderings simulated, so one it misses, or a reordering farther than three verses, would go unseen. Before the test, and with its first form, the rule placed Malachi 4:4 to 4:6 and then Exodus 20:13 to 15 wrongly; others of that kind may remain.
- That an LXX verse and the English verse it lines up with hold the same words: an address says where a verse stands. The verse test removes the verses whose edges Swete marks, and reads no edge it does not mark.
- That an unmapped verse has no English counterpart: most unmapped verses are unmapped because the rule could not prove where they go (a chapter of another length, a reordering, a tie), not because the LXX lacks them.
- That the keys of `works` or the counterparts (2 Esdras as Ezra and Nehemiah, 1 to 4 Kingdoms as Samuel and Kings) are the source's: they are run C's, and only the check places a verse.
- Anything about how a verse should be read, or which Greek text is earlier or better.

## Verification record

- 2026-11-09 12:42 CT: the session reran `python -B tools/build_cells.py --verify` independently of run P0 (result: match on every file) and confirmed the quote checker output on KINGDOM-OF-GOD.md was unchanged. Run A (2026-11-09, in progress) extends the Greek witness to 27 books and records it in the ledger as a spend and a produce.
- 2026-11-09 13:08 CT (run A): after the rebuild, `--verify` match on every file (ledger 7 lines, 2 spent copies checked). A second and a third build left every file in texts/cells byte-identical. Tamper tests: a rewritten genesis line, a dropped line 6 and a missing spent copy each made `--verify` exit 1; the rewritten genesis line also made the build exit 2; every file was restored byte for byte (texts/A-baseline/tamper-test.txt). All 3,768 Gospel verse cell ids are unchanged, in the same order.
- 2026-11-09 17:50 CT (run B1, checked by the session). The session reran `--verify` after the Hebrew witness was added, and every cell file the builder checks matched. The store now holds 23,213 Hebrew verse cells, recorded by one produce line in the ledger. The gate on theme 1 still says READY. Three spot prints confirm the verse map. English Malachi 4:5 shows Hebrew Malachi 3:23. English Joel 2:28 shows Hebrew Joel 3:1. Job 6:1 says no Hebrew is placed, because Job 6 is the one chapter left unmapped. What this adds: an Old Testament verse can now be read in Hebrew beside the English, and later runs can check Hebrew quotations against these cells.
- 2026-11-09 (run B2). The Hebrew layer now rebuilds from the download with the tools in `tools/`, byte for byte. The store holds 1,260 qere cells, one per Ketiv/Qere pair, checked against the source's OSIS files. The wlc witness was spent and produced with the reason "run B2: qere cells" (ledger 12 lines). `build_cells.py --verify`, `build_claims.py --verify`, the index `--verify` and `build_graph.py --verify` all match, and the gate on theme 1 says READY. Hebrew quotations are located in the wlc cells, and theme 1's outputs did not change. Job 6 stays unmapped, and the 31 flagged windows all read as aligned (section 13.7). What this adds: Hebrew can be searched, quoted and checked like the Greek, and the form read aloud stands beside the form written. To be checked by the session.
- 2026-11-09 (run E). The store holds 344,799 xref cells, one per cross reference of the openbible.info data (CC BY 4.0, read on its page before the download), each with scope public and the label "imported judgment: crowd-voted cross reference (openbible.info), not a claim of the text". The openbible-xref witness was produced with the reason "run E: cross references" (ledger 13 lines). Every reference resolved; 88,150 ranges are kept as given and expanded to their verses. `build_cells.py --verify`, `build_claims.py --verify`, the index `--verify` and `build_graph.py --verify` (now also over `graph-xref.jsonl`) all match, and the gate on theme 1 says READY. What this adds: from any verse, the places readers have linked to it, each one labeled as their judgment. To be checked by the session.
- 2026-11-09 (run F1). The store holds 305,507 Hebrew word cells (witness oshb-morph, from the OSHB morph files on disk, CC BY 4.0) and 137,206 Greek word cells (witness morphgnt, from MorphGNT's SBLGNT at commit aaed91e5, whose lemmas and parsing are CC BY-SA 3.0, ShareAlike: every file built from them carries that license). Each word cell has scope public and a label saying its lemma and morphology are imported judgment, not a claim of the text. The two witnesses were produced with the reasons "run F1: Hebrew words" and "run F1: Greek words" (ledger 15 lines). Every Hebrew verse rebuilds exactly from its words; 7,909 Greek verses reproduce their sblgnt verse cells from MorphGNT's words, and the 30 that do not (John 7:53 to 8:11, and 18 with a difference of punctuation, sigla, capitals or spacing) get no word cells and are listed in the witness. Two lemma views (lemma-greek.jsonl, lemma-hebrew.jsonl) are built and verified by build_graph.py. `build_cells.py --verify`, `build_claims.py --verify`, the index `--verify` and `build_graph.py --verify` all match, and the gate on theme 1 says READY. What this adds: every word of the Hebrew and of nearly all the Greek can be looked up with its lemma and parsing, and every verse where a lemma stands can be listed, each answer labeled as the source's analysis. To be checked by the session.
- 2026-11-09 (run F2). The store holds 8,674 Hebrew and 5,523 Greek lexicon cells, one per entry of the Open Scriptures edition of Strong's dictionaries (github.com/openscriptures/strongs at commit 0acd2f25, the two JS files; the repository has no license of its own, and the files state "CC-BY-SA" with no version, honored as stated: attribution and ShareAlike). Each cell has scope public and the label "imported judgment: Strong's 1890 dictionary entry (Open Scriptures edition), not a claim of the text". The two witnesses were produced with the reasons "run F2: Strong's Hebrew" and "run F2: Strong's Greek" (ledger 17 lines). Every numbered Hebrew lemma part of the word cells resolves to a Hebrew entry by its digits (none unresolved). A view, greek-lemma-strongs.jsonl, links each of the 5,450 MorphGNT lemmas to the Strong's Greek entry with the same lemma after NFC and one breathing rule: 4,839 linked (97.5 percent of the words), 7 ambiguous and 604 unlinked, each listed, none guessed. `build_cells.py --verify` and `build_graph.py --verify` (now also over the link view) match, and the gate on theme 1 says READY. What this adds: from any word, Greek or Hebrew, its Strong's number and entry, and from any entry the verses where it stands, each answer labeled as imported judgment. To be checked by the session.
- 2026-11-09 (run F3). The store holds 429,503 link cells (witness bsb-tables, from the BSB Translation Tables, https://bereanbible.com/bsb_tables.tsv, public domain by the publisher's terms, read before the download), each with scope public and the label "imported judgment: the BSB translators' word alignment, not a claim of the text". The English of the tables reproduces all 31,102 BSB verse cells; in 30,327 verses the tables' words line up one for one with the word cells (OT 23,029 of 23,145, NT 7,298 of 7,957), and each of their words is named by one link cell with the span of its English in the verse; the other 775 verses are listed with their reasons and get no link. The witness was produced with the reason "run F3: BSB word links", after the strongs-hebrew witness was spent and produced with "run F3: lexicon label year" (its label now says 1894, as its file does; ledger 20 lines). The Greek lemma to Strong's view now also drops the iota subscript (22 lemmas more, decided from the tables' evidence) and links 531 more lemmas by the tables' pairing; 51 stay unlinked. `build_cells.py --verify` and `build_graph.py --verify` match, and the gate on theme 1 says READY. What this adds: for any English word of nearly every BSB verse, the Hebrew or Greek word behind it and its Strong's number, as the translators aligned them, each answer labeled as their judgment. To be checked by the session.
- 2026-11-10 (run C). The store holds 29,372 Septuagint verse cells (witness lxx-first1kgreek: H. B. Swete's *The Old Testament in Greek* as First1KGreek digitized it, commit ed91552c, 55 works; CC BY-SA 4.0, read in every file's header before the download, with ShareAlike). Each keeps the LXX's own numbering in `lxx_address`; 10,527 also name the English verse they line up with, placed by a chapter rule built on run B1's anchor check (no offset typed in; controls 0 of 1,254 and 0 of 55) and a verse test, added and then made stricter after the first two builds placed Malachi 4:4 to 4:6 and Exodus 20:13 to 15 wrongly (it finds 98 in 100 of the reorderings simulated). The witness was produced with the reason "run C: Septuagint", then spent and produced again twice, each time with a reason that names what was found (ledger 25 lines). Ecclesiastes has no text in the source. The text keeps the digitization's OCR errors and page marks, counted in the witness, and corrects none. `build_cells.py --verify` and `build_graph.py --verify` match, an independent script reproduces every text and address, and the gate on theme 1 says READY. What this adds: the Greek Old Testament the New Testament quotes, verse by verse beside the Hebrew and the English where a check can place it, and in its own numbering everywhere. To be checked by the session.
