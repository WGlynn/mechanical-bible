# The Mechanical Bible

Read it here: https://mechanical-bible.vercel.app

The whole Bible in English beside the Greek and Hebrew it was translated from. Click a verse number and a column opens with
the original words, what each one means in Strong's dictionary, where printed Greek editions differ, and other verses that
connect to it.

"Mechanical" means programs copy the texts and check the quotations. They do not decide what a passage means.

## Know this first

- **An AI did most of the work.** Claude, an AI, drafted the study and wrote the code, directed by Will Glynn.
- **No outside expert has reviewed it.** Not the code, not the study.
- **What the study says about traditions and scholars came from the AI's memory.** It is labeled that way in the text and has not
  been checked against their books.
- **It is not a new translation, and it is not work on ancient manuscripts.** It shows other people's published texts, dictionaries and
  links side by side.
- **A quotation check is a small promise.** It proves the words match the text on disk. It does not prove the verse was used fairly.

If you read Greek or Hebrew, telling us what we got wrong is the most useful thing you can do. Please open an issue.

## Run it

You need Python 3.12 or later. Nothing else to install.

Open the site on your own computer:

    python -m http.server 8000 --directory site

then go to http://localhost:8000

Print a passage, search, or see where the printed Greek editions differ:

    python -I tools/verse.py John 3:16
    python -I tools/verse.py Ps 23:1-3
    python -I tools/verse.py grep βασιλε Matt
    python -I tools/verse.py apparatus Luke 17:21

Check the Bible quotations in something you wrote:

    python -I tools/check_quotes.py your-file.md

It looks at every quoted string of three words or more, so a quotation from anywhere else is listed as unmatched too. It checks
against the Berean Standard Bible only; quotations from another translation will not match.

## What is here

| Folder | What it holds |
|---|---|
| `site/` | The website, ready to serve: one page, one script, one stylesheet, and the data they read |
| `frontend/` | The same page, script and stylesheet; `tools/build_site.py` copies them into `site/` |
| `texts/` | The English, Greek and Hebrew texts, with a record of where each came from in `texts/README.md` |
| `tools/` | The programs that read, check and build |

**What is not here:** the word-by-word database the site is built from (632 MB, with files too big for GitHub) and the original
downloads. The programs that build it are here and each source is named in `texts/README.md`, but a full rebuild from
fresh downloads **has not been tested**. The commands above work without it. Most of the other programs need it. Some comments in the code
mention working notes that are not in this repository.

## License

What we made is under the MIT license: use it, change it, sell it, no need to ask. The texts and data belong to other people and
keep their own licenses, listed with the credit each one asks for in [DATA-LICENSES.md](DATA-LICENSES.md). The English Bible is
public domain. Some of the word data is share alike, which means anything you make from it has to carry the same license.
