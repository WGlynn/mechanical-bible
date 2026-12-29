# Licenses of the texts and data

The MIT license in `LICENSE` covers only what we made: the code, the page, and the study's own wording. Everything below belongs to other people and keeps its own license. If you reuse it, credit them. Where a license says SA (share alike), anything you make from that data has to carry the same license.

The files in `site/data/ch/` and `site/data/lex/` combine several of these sources, so all of their terms apply there, share alike included.

## Berean Standard Bible (BSB)

- License: public domain (dedicated by the Berean Bible Translation Committee)
- Source: https://bereanbible.com/bsb.txt

## SBL Greek New Testament (SBLGNT): Michael W. Holmes, The Greek New Testament: SBL Edition (2010)

- License: CC BY 4.0
- Credit: SBL Greek New Testament (SBLGNT), Michael W. Holmes, editor. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. Licensed under a Creative Commons Attribution 4.0 International License (https://creativecommons.org/licenses/by/4.0/). Source: https://github.com/LogosBible/SBLGNT.
- Source: https://github.com/LogosBible/SBLGNT (data/sblgnt/text)

## SBLGNT apparatus (variation units comparing SBLGNT with WH, Treg, NIV, RP)

- License: CC BY 4.0
- Credit: SBL Greek New Testament (SBLGNT), Michael W. Holmes, editor. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. Licensed under a Creative Commons Attribution 4.0 International License (https://creativecommons.org/licenses/by/4.0/). Source: https://github.com/LogosBible/SBLGNT.
- Source: https://github.com/LogosBible/SBLGNT (data/sblgntapp/text)

## Westminster Leningrad Codex (WLC 4.20) in the Open Scriptures Hebrew Bible encoding (OSHB)

- License: CC BY 4.0
- Credit: Original work of the Open Scriptures Hebrew Bible available at https://github.com/openscriptures/morphhb
- Source: https://github.com/openscriptures/morphhb (the OSIS book files and VerseMap.xml)
- Note: LICENSE.md in the download (copied to texts/wlc/LICENSE.md) says: 'This work is based on *The Westminster Leningrad Codex*, which is in the public domain.' It licenses the work CC BY 4.0, prescribes the line in the attribution field, and adds: 'You do not have to comply with the license for elements of the material in the public domain or where your use is permitted by an applicable exception or limitation.' The texts here are extracted from the OSHB's OSIS files, so they carry the CC BY 4.0 terms and the attribution line

## H. B. Swete, The Old Testament in Greek according to the Septuagint, as digitized by First1KGreek (Open Greek and Latin, University of Leipzig)

- License: CC BY-SA 4.0
- Credit: Henry Barclay Swete, ed., The Old Testament in Greek according to the Septuagint (Cambridge University Press; the volumes digitized: vol. 1, 1901; vol. 2, 1896; vol. 3, 1905). Digital text: First1KGreek (the First Thousand Years of Greek project), Open Greek and Latin, University of Leipzig, corrected and encoded by Digital Divide Data, https://github.com/OpenGreekAndLatin/First1KGreek (data/tlg0527), commit ed91552c52530c8f5a3ddf2dd767e899372a804c, DOI 10.5281/zenodo.596723, licensed CC BY-SA 4.0 (https://creativecommons.org/licenses/by-sa/4.0/). Changes made here: the verse text is extracted from the TEI files (notes and headings left out, whitespace runs made one space, Unicode NFC), and an English (BSB) verse address is added where a stated check places one.
- Source: https://github.com/OpenGreekAndLatin/First1KGreek (data/tlg0527)
- Note: Each of the 55 TEI files says in its teiHeader (publicationStmt, availability, licence with the target https://creativecommons.org/licenses/by-sa/4.0/): 'Available under a Creative Commons Attribution-ShareAlike 4.0 International License'. Every build checks that sentence and target in every file. The repository's license.md (listed in files) is the CC BY-SA 4.0 legal text, and its .zenodo.json (saved as zenodo.json) says CC-BY-SA-4.0. ShareAlike: a file that copies this text (these verse cells, this witness, and any published file that joins them with other material) must be offered under CC BY-SA 4.0 too. The scope field says public: PROTOCOL.md section 4 does not yet list this source, so that placement is run C's reading of the license, for the session to confirm. The source survey is texts/C-sources.md.

## MorphGNT: SBLGNT Edition (J. K. Tauber, ed.): lemma, part of speech and parsing of each word of the SBL Greek New Testament

- License: CC BY-SA 3.0
- Credit: Tauber, J. K., ed. (2017) _MorphGNT: SBLGNT Edition_. Version 6.12 [Data set]. https://github.com/morphgnt/sblgnt DOI: 10.5281/zenodo.376200 (the citation the README gives; the files are of the later commit aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d, 2024-01-21). Lemmas, parts of speech and parsing licensed CC BY-SA 3.0 (http://creativecommons.org/licenses/by-sa/3.0/). Changed: each word is copied as given into a cell with its verse address and its position; verses whose words do not reproduce the SBLGNT verse cells are left out. The Greek text is the SBLGNT: SBL Greek New Testament (SBLGNT), Michael W. Holmes, editor. Copyright 2010 by the Society of Biblical Literature and Logos Bible Software. Licensed under a Creative Commons Attribution 4.0 International License (https://creativecommons.org/licenses/by/4.0/). Source: https://github.com/LogosBible/SBLGNT.
- Source: https://github.com/morphgnt/sblgnt (commit aaed91e57c8e4a8dc9a2383e129ca5e75fe6393d)
- Note: license_text is lines 7 to 9 of the repository's README.md (listed in files), joined by one space, read 2026-11-09 20:26 CT (2026-11-10T02:26Z); the repository has no LICENSE file. What MorphGNT adds, the lemmas, parts of speech and parsing codes, is licensed CC BY-SA 3.0 (the link is to creativecommons.org/licenses/by-sa/3.0/). ShareAlike: every file built from it carries the same license, CC BY-SA 3.0: texts/cells/words-morphgnt.jsonl, this witness cell, and the view texts/cells/lemma-greek.jsonl, whose every line names the license too. The text itself: the README says it is subject to the SBLGNT EULA, the SBLGNT's license of 2010 (the page was not read in run F1, which had the network for MorphGNT only). The base holds the SBLGNT text under CC BY 4.0 from the publisher's own repository (the sblgnt witness), and word cells are made only for the verses whose MorphGNT words reproduce those verse cells (alignment_rule), so their text is that text. Scope: PROTOCOL.md section 4 lists the public sources and does not name CC BY-SA; the scope field public is run F1's reading that CC BY-SA 3.0 allows publication with attribution and ShareAlike, for the session to confirm

## Open Scriptures Hebrew Bible morphology: the lemma (Strong's-based) and morph of each word of the WLC

- License: CC BY 4.0
- Credit: Original work of the Open Scriptures Hebrew Bible available at https://github.com/openscriptures/morphhb
- Source: https://github.com/openscriptures/morphhb (the lemma and morph attributes of the OSIS book files)
- Note: The OSHB's LICENSE.md (texts/wlc/LICENSE.md, hashed by the wlc witness) licenses the work CC BY 4.0 and prescribes the attribution line. Every OSIS book file says what the two attributes are: its header declares <workPrefix path="//w/@lemma" osisWork="Strong"/>, the work "A Concise Dictionary of the Words in the Hebrew Bible" by James Strong (1894; refSystem Dict.Strongs), and <workPrefix path="//w/@morph" osisWork="OSHM"/>, the Open Scriptures Hebrew Morphology (rights: Creative Commons Attribution 4.0). So a lemma is the OSHB's Strong's-based number for each part of the word. The files on disk do not explain the one-letter parts (b, c, d, i, k, l, m, s), the letter after a number (1254 a) or a final + (1177+); the cells keep them as given

## BSB Translation Tables (Berean Standard Bible): the translators' table of each Hebrew, Aramaic and Greek word with its English

- License: public domain (the Berean Bible texts, dedicated April 30, 2023)
- Credit: The Holy Bible, Berean Standard Bible, BSB is produced in cooperation with Bible Hub, Discovery Bible, OpenBible.com, and the Berean Bible Translation Committee. This text of God's Word has been dedicated to the public domain. (Attribution 'appreciated but not required', berean.bible/terms.htm.) Word alignment from the BSB Translation Tables, https://bereanbible.com/bsb_tables.tsv (Last-Modified 2026-10-27). Changed: each row with a Hebrew, Aramaic or Greek word copied into a link cell with its English, its Strong's number and the word cell it lines up with
- Source: https://bereanbible.com/bsb_tables.tsv (listed on https://berean.bible/downloads.htm)
- Note: Read 2026-11-10T04:32:39Z to 04:33:39Z (2026-11-09 22:32 to 22:33 CT) before the download, from the pages bereanbible.com links as Free Licensing and Free Downloads (kept in pages/ and hashed in files). The tables file states no terms of its own (its first 8,192 bytes, read first: a header row and data rows). The downloads page lists BSB Translation Tables (xlsx and tsv) under 'Berean Standard Bible (Current, updated to 3rd Printing)', and the files are on bereanbible.com. Reading: the dedication of the Berean Bible texts covers the tables offered with them. Scope public. The terms page also asks that 'derivative works that vary from the official text' not use the Berean name: the link cells copy the tables' English as given and change no word of the BSB

## Bible Cross References, OpenBible.info (cross_references.txt, votes as of 2026-11-09)

- License: CC BY 4.0
- Credit: Cross references from Bible Cross References, OpenBible.info, https://www.openbible.info/labs/cross-references/ (data: https://a.openbible.info/data/cross-references.zip, votes as of 2026-11-09), licensed under a Creative Commons Attribution License (CC BY 4.0, http://creativecommons.org/licenses/by/4.0/). Changed: each pair is kept as given, a range is also listed as the verses it covers, and the pairs are rearranged into cells.
- Source: https://a.openbible.info/data/cross-references.zip (the link 'Download all the cross-reference data' on https://www.openbible.info/labs/cross-references/)
- Note: The sentence stands on https://www.openbible.info/labs/cross-references/, the page that links the download, read 2026-11-09 19:31 CT (2026-11-10T01:31:37Z); its HTML is kept as _raw/openbible-xref/cross-references-page.html, listed in files. Its words 'Creative Commons Attribution License' link to http://creativecommons.org/licenses/by/4.0/ (rel=license), so the license is recorded as CC BY 4.0. The data file's first line ends '#www.openbible.info CC-BY 2026-11-09'. The page also says: 'This data draws primarily from public-domain sources, especially the Treasury of Scripture Knowledge, which provides most of the data. It also includes data (to seed the initial votes) from my Topical Bible and Twitter Bible Search.' Its notice that Scripture quotations are taken from the ESV concerns quotations on the site: the data file holds verse references and votes only (measured: printable ASCII, three fields per line)

## Strong's Greek dictionary (Open Scriptures JSON edition): Dictionary of Greek Words taken from Strong's Exhaustive Concordance, by James Strong

- License: CC BY-SA (no version stated)
- Credit: Strong's Greek dictionary: James Strong, Dictionary of Greek Words taken from Strong's Exhaustive Concordance (1890). JSON version: Copyright 2009, Open Scriptures, CC-BY-SA (no version stated), https://github.com/openscriptures/strongs, greek/strongs-greek-dictionary.js at commit 0acd2f251c2d35ff8db2dece4e0593979d3ac223 (2021-07-15); derived from the XML version prepared in 2006 by Ulrik Petersen (http://ulrikp.org). Changed: each entry copied into a cell with its number, every value as given in Unicode NFC, the keys renamed as source_fields gives
- Source: https://github.com/openscriptures/strongs (commit 0acd2f251c2d35ff8db2dece4e0593979d3ac223, greek/strongs-greek-dictionary.js)
- Note: license_text is line 11 of the comment at the top of _raw/strongs/greek/strongs-greek-dictionary.js (listed in files; the whole comment is source_header), without its leading ' * ', read 2026-11-09 21:31 CT (2026-11-10T03:31Z) from the file's first 6,144 bytes before the file was downloaded whole. The repository has no license of its own: no LICENSE or README file in the commit's tree (api-tree.json), no license field in package.json, and the GitHub API reports none. Its other files state other terms: the XML this file is derived from is greek/StrongsGreekDictionaryXML_1.4/strongsgreek.xml (Ulrik Petersen's XML, version 1.4), whose prologue says "Public Domain -- Copy Freely"; strongs-dictionary.xhtml and build.pl say GPL 3.0. Strong's own text is public domain. The terms of this file are honored as it states them: CC-BY-SA, so attribution and ShareAlike; the version is not stated (that a statement of 2009 means 3.0 is a reading, not on disk). ShareAlike: every file built from these cells carries CC BY-SA too: texts/cells/lexicon-strongs-greek.jsonl, this witness cell, and the view texts/cells/greek-lemma-strongs.jsonl, which also carries MorphGNT's CC BY-SA 3.0. Scope public: the reading of CC BY-SA the session confirmed for MorphGNT's CC BY-SA 3.0 (PROTOCOL.md section 4)

## Strong's Hebrew dictionary (Open Scriptures JSON edition): A Concise Dictionary of the Words in the Hebrew Bible, by James Strong

- License: CC BY-SA (no version stated)
- Credit: Strong's Hebrew dictionary: James Strong, A Concise Dictionary of the Words in the Hebrew Bible, with their Renderings in the King James Version (the file gives 1894). JSON version: Copyright 2010, Open Scriptures, CC-BY-SA (no version stated), https://github.com/openscriptures/strongs, hebrew/strongs-hebrew-dictionary.js at commit 0acd2f251c2d35ff8db2dece4e0593979d3ac223 (2021-07-15); its XML e-text from a source by David Instone-Brewer (www.2LetterLookup.com), with editing, corrections and Unicode transliterations by David Troidl. Changed: each entry copied into a cell with its number, every value as given in Unicode NFC, the keys renamed as source_fields gives
- Source: https://github.com/openscriptures/strongs (commit 0acd2f251c2d35ff8db2dece4e0593979d3ac223, hebrew/strongs-hebrew-dictionary.js)
- Note: license_text is line 9 of the comment at the top of _raw/strongs/hebrew/strongs-hebrew-dictionary.js (listed in files; the whole comment is source_header), without its leading ' * ', read 2026-11-09 21:31 CT (2026-11-10T03:31Z) from the file's first 6,144 bytes before the file was downloaded whole. The repository has no license of its own: no LICENSE or README file in the commit's tree (api-tree.json), no license field in package.json, and the GitHub API reports none. Its other files state other terms: the XML this file is derived from is hebrew/StrongHebrewG.xml, whose OSIS header gives <rights>Public Domain</rights> for the works Strong and G (and, for a third work it keys by the gloss attribute, the Theological Wordbook of the Old Testament, a copyright of 1980; nothing of it is in the JS file or the cells); strongs-dictionary.xhtml and build.pl say GPL 3.0. Strong's own text is public domain. The terms of this file are honored as it states them: CC-BY-SA, so attribution and ShareAlike; the version is not stated (that a statement of 2010 means 3.0 is a reading, not on disk). ShareAlike: every file built from these cells carries CC BY-SA too: texts/cells/lexicon-strongs-hebrew.jsonl, this witness cell. Scope public: the reading of CC BY-SA the session confirmed for MorphGNT's CC BY-SA 3.0 (PROTOCOL.md section 4)

## Verse numbering map (`texts/versification/VerseMap.xml`)

- License: CC BY 4.0, from the same download as the Hebrew text
- Credit: Original work of the Open Scriptures Hebrew Bible available at https://github.com/openscriptures/morphhb
- Changed: `heb-to-eng.json` is made from it, checked against the BSB
