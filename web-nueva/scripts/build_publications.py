#!/usr/bin/env python3
"""Generate the publication list of the web site from publications.bib.

It rewrites, in place, the blocks delimited by
    <!-- BEGIN:name -->  ...  <!-- END:name -->
in publications.html and index.html. Everything outside those blocks is left
untouched, so the pages can be edited by hand as usual.

Run it from the root of the site:   python3 scripts/build_publications.py
GitHub runs it automatically every time the repository changes.
"""
import html
import re
import sys
from pathlib import Path

import bibtexparser
from bibtexparser.bparser import BibTexParser
from pylatexenc.latex2text import LatexNodes2Text

ROOT = Path(__file__).resolve().parent.parent
BIB = ROOT / "publications.bib"
RECENT = 3                      # how many papers appear on the home page

_l2t = LatexNodes2Text(math_mode="verbatim")


def text(tex, strip=True):
    """LaTeX -> plain unicode text, HTML-escaped."""
    t = _l2t.latex_to_text(tex)
    t = t.strip() if strip else re.sub(r"\s+", " ", t)
    return html.escape(t, quote=False)


def rich(tex):
    """LaTeX with \\href, \\emph, \\textbf -> HTML."""
    out, pos = [], 0
    pattern = re.compile(r"\\(href)\{([^}]*)\}\{((?:[^{}]|\{[^{}]*\})*)\}|\\(emph|textit|textbf)\{((?:[^{}]|\{[^{}]*\})*)\}")
    for m in pattern.finditer(tex):
        out.append(text(tex[pos:m.start()], strip=False))
        if m.group(1):
            out.append(f'<a href="{html.escape(m.group(2))}">{rich(m.group(3))}</a>')
        else:
            tag = "b" if m.group(4) == "textbf" else "i"
            out.append(f"<{tag}>{rich(m.group(5))}</{tag}>")
        pos = m.end()
    rest = tex[pos:]
    out.append(text(rest, strip=False))
    return "".join(out).strip()


def authors(field):
    names = [text(a) for a in re.split(r"\s+and\s+", field.strip())]
    if len(names) <= 2:
        return " and ".join(names)
    return ", ".join(names[:-1]) + " and " + names[-1]


def venue(e):
    t = e["ENTRYTYPE"].lower()
    year = text(e.get("year", ""))
    if t == "article":
        parts = [f"<i>{text(e['journal'])}</i>"]
        if e.get("volume"):
            vol = f"<b>{text(e['volume'])}</b>"
            if e.get("number"):
                vol += f"({text(e['number'])})"
            parts.append(" " + vol)
        if e.get("pages"):
            parts.append(", " + text(e["pages"]))
        return "".join(parts) + f" ({year})"
    if t in ("incollection", "inproceedings", "inbook"):
        s = "In: <i>" + text(e.get("booktitle", "")) + "</i>"
        if e.get("editor"):
            eds = authors(e["editor"])
            s += f", {eds}, ed{'s' if ' and ' in eds else ''}."
        if e.get("series"):
            s += ", " + text(e["series"])
            if e.get("volume"):
                s += f" <b>{text(e['volume'])}</b>"
        if e.get("pages"):
            s += ", pp. " + text(e["pages"])
        pub = ", ".join(text(e[k]) for k in ("publisher", "address") if e.get(k))
        return s + f" ({pub + ', ' if pub else ''}{year})"
    s = text(e.get("howpublished", "")) if e.get("howpublished") else "Preprint"
    return s + f" ({year})"


def link_label(url):
    u = url.lower()
    if u.endswith(".pdf") or u.startswith("pdfs/"):
        return "pdf"
    if "arxiv.org" in u:
        return "arXiv"
    if "biorxiv.org" in u:
        return "bioRxiv"
    return "journal"


def buttons(e):
    b = []
    if e.get("pdf"):
        b.append(("pdf", e["pdf"], "btn pdf"))
    if e.get("url"):
        lab = link_label(e["url"])
        b.append((lab, e["url"], "btn pdf" if lab == "pdf" else "btn"))
    if e.get("doi"):
        b.append(("DOI", "https://doi.org/" + e["doi"], "btn"))
    if e.get("eprint") and e.get("archiveprefix", "arXiv").lower() == "arxiv":
        b.append(("arXiv", "https://arxiv.org/abs/" + e["eprint"], "btn"))
    if e.get("biorxiv"):
        b.append(("bioRxiv", "https://doi.org/10.1101/" + e["biorxiv"], "btn"))
    seen, out = set(), []
    for lab, url, cls in b:          # avoid two buttons with the same label
        if lab in seen:
            continue
        seen.add(lab)
        out.append(f'<a class="{cls}" href="{html.escape(url)}">{lab}</a>')
    return out


def entry_html(e, indent="      "):
    title = text(e["title"].strip("{}"))
    lines = [f'<article class="pub" data-year="{text(e["year"])}">',
             f'  <h3 class="pub-title">{title}</h3>',
             f'  <p class="pub-authors">{authors(e["author"])}</p>',
             f'  <p class="pub-venue">{venue(e)}</p>']
    if e.get("note"):
        lines.append(f'  <p class="pub-note">{rich(e["note"])}</p>')
    btn = buttons(e)
    if btn:
        lines.append('  <div class="pub-links">' + "".join(btn) + "</div>")
    lines.append("</article>")
    return "\n".join(indent + l for l in lines)


def replace_block(path, name, content):
    page = path.read_text(encoding="utf-8")
    pat = re.compile(rf"(<!-- BEGIN:{name} -->)(.*?)(\s*<!-- END:{name} -->)", re.S)
    if not pat.search(page):
        sys.exit(f"ERROR: markers BEGIN:{name}/END:{name} not found in {path.name}")
    page = pat.sub(lambda m: m.group(1) + "\n" + content + m.group(3), page)
    path.write_text(page, encoding="utf-8")


def main():
    parser = BibTexParser(common_strings=True)
    parser.ignore_nonstandard_types = False
    parser.homogenize_fields = False
    with open(BIB, encoding="utf-8") as f:
        db = bibtexparser.load(f, parser)
    entries = db.entries
    raw = BIB.read_text(encoding="utf-8")
    declared = re.findall(r"^\s*@(\w+)\s*\{\s*([^,\s]+)", raw, re.M)
    declared = [k for t, k in declared if t.lower() not in ("comment", "string", "preamble")]
    found = {e.get("ID") for e in entries}
    lost = [k for k in declared if k not in found]
    if lost:
        sys.exit("ERROR: these entries could not be read (check braces and commas just before them): "
                 + ", ".join(lost))
    problems = [e.get("ID", "?") for e in entries
                if not all(e.get(k) for k in ("title", "author", "year"))]
    if problems:
        sys.exit("ERROR: these entries lack title, author or year: " + ", ".join(problems))
    if len(entries) < 10:
        sys.exit(f"ERROR: only {len(entries)} entries read from publications.bib; refusing to publish")

    # newest first; within a year keep the order of the .bib file
    order = sorted(range(len(entries)), key=lambda i: (-int(entries[i]["year"][:4]), i))
    entries = [entries[i] for i in order]
    years = []
    for e in entries:
        if e["year"] not in years:
            years.append(e["year"])

    blocks = []
    for y in years:
        blocks.append(f'      <h2 class="year-head" id="y{y}">{y}</h2>')
        blocks += [entry_html(e) for e in entries if e["year"] == y]
    replace_block(ROOT / "publications.html", "publications", "\n".join(blocks))

    jump = " ".join(f'<a href="#y{y}">{y}</a>' for y in years)
    replace_block(ROOT / "publications.html", "years", f"        {jump}")
    span = f"{len(entries)} publications, {years[-1]}\u2013{years[0]}"
    replace_block(ROOT / "publications.html", "count", f"      <p class=\"page-intro\">{span}</p>")

    replace_block(ROOT / "index.html", "recent",
                  "\n".join(entry_html(e, "        ") for e in entries[:RECENT]))
    print(f"OK: {len(entries)} publications written to publications.html and index.html")


if __name__ == "__main__":
    main()
