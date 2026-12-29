#!/usr/bin/env python
"""Concatenate parts/<stem>.partNN.md (sorted) into <stem>.md beside parts/.
Usage: python -I assemble_parts.py <theme-dir> <stem> [<stem> ...]
Refuses to overwrite a whole file that is not byte-identical to the concatenation of its parts' prefix (safety: never clobber hand edits)."""
import sys, os, glob
theme = sys.argv[1]
for stem in sys.argv[2:]:
    parts = sorted(glob.glob(os.path.join(theme, "parts", stem + ".part*.md")))
    if not parts:
        print(stem, "no parts"); continue
    text = "".join(open(p, encoding="utf-8").read() for p in parts)
    out = os.path.join(theme, stem + ".md")
    if os.path.exists(out):
        old = open(out, encoding="utf-8").read()
        if old == text:
            print(stem, "already assembled, identical"); continue
        if not text.startswith(old):
            print(stem, "REFUSED: existing whole file is not a prefix of the parts; inspect by hand"); continue
    open(out, "w", encoding="utf-8").write(text)
    print(stem, "assembled from", len(parts), "parts,", len(text.split()), "words")
