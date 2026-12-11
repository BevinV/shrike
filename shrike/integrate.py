"""One call for whatever your parser returned: shrike.mark(pdf, output), and shrike.wrap(parser).

mark() recognises, without importing any parser:
  str                                   Markdown, or HTML when it starts with an HTML tag (or format="html")
  list of str                           one Markdown string per page, in page order
  Docling ConversionResult / DoclingDocument          -> marked Markdown string
  MarkItDown DocumentConverterResult                  -> marked Markdown string
  PyMuPDF4LLM to_markdown(page_chunks=True) chunks    -> same chunks, "text" marked
  LangChain Documents (page_content, metadata)        -> copies, page_content marked
  LlamaIndex Documents / nodes (text, metadata)       -> copies, text marked
  Unstructured elements (metadata.coordinates)        -> copies, text marked inside each element's box
  dicts with page / bbox / text                       -> mark_elements() (pass unit= / origin= for the boxes)
Chunks and documents that carry a page number are marked with that page's spans only.
"""
from __future__ import annotations

import copy
import re

from .apply import mark_elements, mark_markdown
from .detect import detect

_HTML_START = re.compile(r"\s*(<!doctype|<html|<body|<div|<p[\s>]|<table|<h[1-6][\s>]|<section|<article)", re.I)


def _page_sizes(pdf):
    import pypdfium2 as pdfium
    doc = pdfium.PdfDocument(pdf)
    try:
        return {i: (doc[i].get_width(), doc[i].get_height()) for i in range(len(doc))}
    finally:
        doc.close()


def _page_of(meta):
    """0-based page index from common metadata keys, or None."""
    if not isinstance(meta, dict):
        return None
    for key, base in (("page_number", 1), ("page", 0), ("page_label", 1)):
        v = meta.get(key)
        if isinstance(v, int) or (isinstance(v, str) and v.strip().isdigit()):
            return int(v) - base
    return None


def _on_page(spans, page):
    return spans if page is None else [s for s in spans if int(s.get("page", 0)) == page]


def _mark_str(text, spans, html, replace):
    return mark_markdown(text, spans, html=html, replace=replace)


def mark(pdf, output, spans=None, format=None, replace=True, unit="pt", origin="top", dpi=None, **detect_kw):
    """Add strike / underline marks from `pdf` to a parser's `output` (see the module docstring for what it accepts).

    spans    reuse spans from shrike.detect(); otherwise they are detected here (detect_kw: pages, mode, lang, words, ...)
    format   "markdown" or "html" for string output; guessed when None
    replace  replace the parser's own strike / underline marks (default) or keep them and only add missing ones
    unit / origin / dpi  describe the boxes of plain element dicts, as in shrike.words.from_items
    """
    if spans is None:
        spans = detect(pdf, **detect_kw)

    def as_text(s, page=None):
        html = format == "html" or (format is None and bool(_HTML_START.match(s)))
        return _mark_str(s, _on_page(spans, page), html, replace)

    if isinstance(output, str):
        return as_text(output)
    if hasattr(output, "document") and hasattr(output.document, "export_to_markdown"):      # Docling ConversionResult
        return as_text(output.document.export_to_markdown())
    if hasattr(output, "export_to_markdown"):                                                # DoclingDocument
        return as_text(output.export_to_markdown())
    if hasattr(output, "text_content") and isinstance(getattr(output, "text_content"), str):  # MarkItDown result
        return as_text(output.text_content)
    if not isinstance(output, (list, tuple)):
        raise TypeError(f"shrike.mark: don't know how to mark a {type(output).__name__}; pass its Markdown/HTML "
                        "string, or use shrike.detect() + mark_markdown / mark_elements")
    items = list(output)
    if not items:
        return []
    first = items[0]
    if isinstance(first, str):                                       # one string per page
        return [as_text(s, i) for i, s in enumerate(items)]
    if isinstance(first, dict) and "bbox" in first:                  # plain element dicts
        sizes = _page_sizes(pdf) if (unit == "norm" or origin == "bottom") else None
        return mark_elements(items, spans, unit=unit, origin=origin, page_sizes=sizes, dpi=dpi,
                             html=format == "html", replace=replace)
    if isinstance(first, dict) and "text" in first:                  # PyMuPDF4LLM page chunks and similar
        out = []
        for ch in items:
            new = dict(ch)
            new["text"] = as_text(ch.get("text") or "", _page_of(ch.get("metadata")))
            out.append(new)
        return out
    if hasattr(first, "page_content"):                               # LangChain Documents
        out = []
        for d in items:
            new = copy.copy(d)
            new.page_content = as_text(d.page_content, _page_of(getattr(d, "metadata", None)))
            out.append(new)
        return out
    meta = getattr(first, "metadata", None)
    if meta is not None and hasattr(meta, "coordinates"):            # Unstructured elements
        return _mark_unstructured(pdf, items, spans, replace)
    if hasattr(first, "text") and isinstance(meta, dict):            # LlamaIndex Documents / nodes
        out = []
        for d in items:
            new = d.model_copy() if hasattr(d, "model_copy") else copy.copy(d)
            marked = as_text(d.text, _page_of(d.metadata))
            if hasattr(new, "set_content"):
                new.set_content(marked)
            else:
                new.text = marked
            out.append(new)
        return out
    raise TypeError(f"shrike.mark: don't know how to mark a list of {type(first).__name__}")


def _mark_unstructured(pdf, elements, spans, replace):
    """Unstructured elements: each gets the marked words inside its own box (so table cells are marked one by one)."""
    dicts, keep = [], []
    for i, el in enumerate(elements):
        c = getattr(el.metadata, "coordinates", None)
        page = getattr(el.metadata, "page_number", None)
        if c is None or not getattr(c, "points", None) or page is None:
            continue
        xs = [p[0] for p in c.points]; ys = [p[1] for p in c.points]
        W, H = float(c.system.width), float(c.system.height)
        y0, y1 = min(ys) / H, max(ys) / H
        if "CARTESIAN" in str(getattr(c.system, "orientation", "")).upper():   # y grows upwards
            y0, y1 = 1 - y1, 1 - y0
        dicts.append(dict(page=int(page) - 1, bbox=[min(xs) / W, y0, max(xs) / W, y1], text=el.text or ""))
        keep.append(i)
    out = [copy.copy(el) for el in elements]
    if dicts:
        marked = mark_elements(dicts, spans, unit="norm", page_sizes=_page_sizes(pdf), replace=replace)
        for i, m in zip(keep, marked):
            out[i].text = m["text"]
    return out


def wrap(parser, **mark_kw):
    """parser(pdf, ...) -> output  becomes  pdf -> the same output with strike / underline marks added.

        parse = shrike.wrap(pymupdf4llm.to_markdown)
        md = parse("contract.pdf")
    """
    def wrapped(pdf, *args, **kwargs):
        return mark(pdf, parser(pdf, *args, **kwargs), **mark_kw)
    wrapped.__name__ = getattr(parser, "__name__", "parser") + "_with_shrike"
    wrapped.__doc__ = f"{getattr(parser, '__name__', 'parser')} with shrike's strike / underline marks added."
    return wrapped
