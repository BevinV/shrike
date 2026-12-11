"""shrike.mark / shrike.wrap give the same marks as mark_markdown / mark_elements, whatever the parser output looks like."""
import os
from types import SimpleNamespace as NS

import pytest
import pypdfium2 as pdfium

import shrike

DATA = os.path.join(os.path.dirname(__file__), "data")
PDF = os.path.join(DATA, "c000000.pdf")


@pytest.fixture(scope="module")
def page():
    spans = shrike.detect(PDF)
    assert spans
    doc = pdfium.PdfDocument(PDF)
    text = doc[0].get_textpage().get_text_bounded()
    W, H = doc[0].get_width(), doc[0].get_height()
    return spans, text, shrike.mark_markdown(text, spans), (W, H)


def test_string_and_page_list(page):
    spans, text, want, _ = page
    assert shrike.mark(PDF, text, spans=spans) == want
    assert shrike.mark(PDF, [text], spans=spans) == [want]
    assert "~~" in want or "<u>" in want


def test_html_string_gets_tags(page):
    spans, text, _, _ = page
    out = shrike.mark(PDF, "<p>" + text + "</p>", spans=spans)
    assert "~~" not in out and ("<s>" in out or "<u>" in out)


def test_docling_and_markitdown_like(page):
    spans, text, want, _ = page
    doc = NS(export_to_markdown=lambda: text)
    assert shrike.mark(PDF, NS(document=doc), spans=spans) == want
    assert shrike.mark(PDF, doc, spans=spans) == want
    assert shrike.mark(PDF, NS(text_content=text, markdown=text), spans=spans) == want


def test_page_chunks_langchain_llamaindex_like(page):
    spans, text, want, _ = page
    chunks = shrike.mark(PDF, [{"text": text, "metadata": {"page_number": 1}}], spans=spans)
    assert chunks[0]["text"] == want
    lc = shrike.mark(PDF, [NS(page_content=text, metadata={"page": 0})], spans=spans)
    assert lc[0].page_content == want
    li_doc = NS(text=text, metadata={"page_label": "1"})
    li = shrike.mark(PDF, [li_doc], spans=spans)
    assert li[0].text == want and li_doc.text == text          # a copy is marked, the input is untouched
    assert shrike.mark(PDF, [{"text": text, "metadata": {"page_number": 2}}], spans=spans)[0]["text"] == text


def test_elements_and_unstructured_like(page):
    spans, text, _, (W, H) = page
    whole = [{"page": 0, "bbox": [0, 0, W, H], "text": text}]
    want = shrike.mark_elements(whole, spans)[0]["text"]
    assert shrike.mark(PDF, whole, spans=spans)[0]["text"] == want
    coords = NS(points=((0, 0), (0, 1000), (500, 1000), (500, 0)), system=NS(width=500, height=1000, orientation="SCREEN"))
    el = NS(text=text, metadata=NS(coordinates=coords, page_number=1))
    out = shrike.mark(PDF, [el], spans=spans)
    assert out[0].text == want and el.text == text


def test_wrap(page):
    spans, text, want, _ = page
    parse = shrike.wrap(lambda pdf: text, spans=spans)
    assert parse(PDF) == want


def test_unknown_type_is_a_clear_error():
    with pytest.raises(TypeError, match="don't know how to mark"):
        shrike.mark(PDF, 42, spans=[])
