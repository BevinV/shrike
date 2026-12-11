import os

import numpy as np
import pytest

import shrike
from shrike.words import from_items, from_liteparse

DATA = os.path.join(os.path.dirname(__file__), "data")


def test_units_and_origins_convert_to_points_from_the_top():
    pts = from_items([dict(page=0, text="a", bbox=[72, 72, 144, 90])])[0][0]
    px = from_items([dict(page=0, text="a", bbox=[200, 200, 400, 250])], unit="px", dpi=200)[0][0]
    norm = from_items([dict(page=0, text="a", bbox=[0.1, 0.1, 0.2, 0.2])], unit="norm", page_sizes={0: (600, 800)})[0][0]
    bottom = from_items([dict(page=0, text="a", bbox=[72, 702, 144, 720])], origin="bottom", page_sizes={0: (612, 792)})[0][0]
    assert (pts["x0"], pts["y0"], pts["y1"]) == (72, 72, 90)
    assert (round(px["x0"]), round(px["y1"])) == (72, 90)
    assert (norm["x0"], norm["y1"]) == (60, 160)
    assert (bottom["y0"], bottom["y1"]) == (72, 90)


def test_liteparse_json():
    doc = {"pages": [{"page": 1, "text_items": [{"text": "hello world", "x": 10, "y": 20, "width": 50, "height": 8}]}]}
    w = from_liteparse(doc)[0][0]
    assert w["text"] == "hello world" and (w["x1"], w["y1"]) == (60, 28)


def test_lines_are_split_into_words_at_ink_gaps():
    from shrike.scan import _split_columns
    box = np.zeros((10, 100), bool)
    for a, b in ((0, 30), (40, 55), (62, 100)):      # three inked words with gaps
        box[2:8, a:b] = True
    assert _split_columns(box, ["alpha", "be", "gammas"]) == [(0, 30), (40, 55), (62, 100)]


@pytest.mark.skipif(not os.path.exists(os.path.join(DATA, "scan.pdf")), reason="no scanned test page")
def test_scanned_page_uses_given_words_instead_of_tesseract():
    pytest.importorskip("cv2")
    from shrike.detect import page_words
    import pypdfium2 as pdfium
    W, H = pdfium.PdfDocument(os.path.join(DATA, "scan.pdf"))[0].get_size()
    items = [dict(text="given words only", x0=0, y0=0, x1=W, y1=40)]
    words, rules, wh, regions = page_words(os.path.join(DATA, "scan.pdf"), 0, items=items)
    assert regions and {w["text"] for w in words} <= {"given", "words", "only"}
