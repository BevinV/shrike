"""Command line.

    shrike detect FILE.pdf [--pages 1,3-5] [--json]        list struck / underlined spans (FILE may be an image)
    shrike mark FILE.pdf PARSED.md [-o OUT.md]             add ~~ ~~ / <s> / <u> marks to a parser's Markdown / HTML
    shrike parse FILE.pdf --with docling [-o OUT.md]        run a parser (docling, pymupdf4llm, markitdown) and mark it
    ... [--words WORDS.json]                                      on scans, use your parser's word boxes (no 2nd OCR)
"""
from __future__ import annotations

import argparse
import json
import sys

from . import __version__
from .apply import mark_markdown
from .detect import detect, load_model


def _pages(spec):
    """'1,3-5' (1-based, as people count pages) -> [0, 2, 3, 4]."""
    if not spec:
        return None
    out = []
    for part in spec.split(","):
        a, _, b = part.partition("-")
        out.extend(range(int(a) - 1, int(b or a)))
    return out


def _run_parser(name, pdf, pages):
    """Markdown from an installed parser."""
    if name == "docling":
        from docling.document_converter import DocumentConverter
        kw = {"page_range": (min(pages) + 1, max(pages) + 1)} if pages else {}
        return DocumentConverter().convert(pdf, **kw).document.export_to_markdown()
    if name == "pymupdf4llm":
        import pymupdf4llm
        return pymupdf4llm.to_markdown(pdf, pages=pages)
    if name == "markitdown":
        from markitdown import MarkItDown
        return MarkItDown().convert(pdf).text_content
    raise ValueError(name)


PARSERS = ("docling", "pymupdf4llm", "markitdown")


def main(argv=None):
    ap = argparse.ArgumentParser(prog="shrike", description=__doc__, formatter_class=argparse.RawTextHelpFormatter)
    ap.add_argument("--version", action="version", version=f"shrike {__version__}")
    sub = ap.add_subparsers(dest="cmd", required=True)
    for name in ("detect", "mark", "parse"):
        p = sub.add_parser(name)
        p.add_argument("pdf", help="a PDF, or an image (PNG, JPEG, TIFF, ...) read as a scanned page")
        if name == "parse":
            p.add_argument("--with", dest="parser", required=True, choices=PARSERS,
                           help="the parser to run (it must be installed, e.g. pip install docling)")
        if name == "mark":
            p.add_argument("markdown", help="the parser's Markdown or HTML for this PDF ('-' for stdin)")
            p.add_argument("--html", action="store_true",
                           help="the parser output is HTML: <s> and <u> everywhere (automatic for .html / .htm files)")
        if name in ("mark", "parse"):
            p.add_argument("-o", "--output", help="write here instead of stdout")
            p.add_argument("--keep_marks", action="store_true",
                           help="keep the parser's own strike/underline marks and only add missing ones (default: "
                                "replace them with shrike's, keeping underlines around links)")
        else:
            p.add_argument("--json", action="store_true", help="one JSON list instead of text lines")
        p.add_argument("--pages", help="1-based pages, e.g. 1,3-5 (default: all)")
        p.add_argument("--mode", default="auto", choices=["auto", "text", "image"],
                       help="auto: text layer when there is one, OCR for scans")
        p.add_argument("--model", help="model JSON (default: the bundled one)")
        p.add_argument("--lang", default="eng", help="Tesseract language(s) for scanned pages, e.g. eng+deu")
        p.add_argument("--words", help="your OCR's / parser's words or lines with boxes for scanned pages: LiteParse "
                       "JSON, or a JSON list of {page, text, bbox:[x0,y0,x1,y1]} in points from the top-left (page 0-based)")
    a = ap.parse_args(argv)

    from .words import load as load_words
    pages = _pages(a.pages)
    if a.cmd == "parse":
        try:
            md = _run_parser(a.parser, a.pdf, pages)
        except ImportError:
            ap.error(f"{a.parser} is not installed: pip install {a.parser}")
        html = False
    elif a.cmd == "mark":
        md = sys.stdin.read() if a.markdown == "-" else open(a.markdown, encoding="utf-8").read()
        html = a.html or a.markdown.lower().endswith((".html", ".htm"))
    try:
        spans = detect(a.pdf, pages=pages, model=load_model(a.model), mode=a.mode, lang=a.lang,
                       words=load_words(a.words) if a.words else None)
    except ValueError as e:
        if "out of range" not in str(e):
            raise
        n = int(str(e).split("has ")[1].split(" page")[0])
        ap.error(f"--pages: the document has {n} page(s); asked for page {max(pages) + 1}")
    if a.cmd == "detect":
        if a.json:
            json.dump(spans, sys.stdout, ensure_ascii=False, indent=1)
            sys.stdout.write("\n")
        else:
            for s in spans:
                sys.stdout.write(f"p{s['page'] + 1}\t{s['kind']}\t{s['source']}\t{s['text']}\n")
        return 0
    out = mark_markdown(md, spans, html=html, replace=not a.keep_marks)
    if a.output:
        open(a.output, "w", encoding="utf-8").write(out)
    else:
        sys.stdout.write(out)
    return 0


if __name__ == "__main__":
    sys.exit(main())
