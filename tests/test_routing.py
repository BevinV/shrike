import os

import pytest

import shrike
from shrike.apply import mark_markdown
from shrike.detect import page_words, scan_regions
from shrike.extract import extract_page, split_at_rule_ends
from shrike.textcheck import text_layer_broken

DATA = os.path.join(os.path.dirname(__file__), "data")


def _words(texts):
    out, x = [], 0.0
    for t in texts:
        out.append(dict(text=t, x0=x, x1=x + 6 * len(t), y0=0, y1=10, chars=[(x + 6 * i, x + 6 * i + 5) for i in range(len(t))]))
        x += 6 * len(t) + 4
    return out


def test_broken_text_layers_are_detected():
    good = _words(("The tenant shall pay the rent on the first day of each month to the landlord at the address "
                   "given in this agreement unless the landlord gives notice of another address in writing").split() * 2)
    garbled = _words(["8VceZWZTReVCW9VdZXBReZCBd", "jiUed", "KZWabWdSf", "CUiV&f", "Pg&ij"] * 12)
    symbols = _words(['&>66*;B', '8?.;7*7,.', '2;.,=8;<', '#;898<*5<'] * 12)
    finnish = _words(("Julkaistu Helsingissä päivänä joulukuuta sosiaali terveysministeriön asetus "
                      "lääkkeiden määräämisestä annetun asetuksen muuttamisesta").split() * 4)
    assert not text_layer_broken(good)
    assert not text_layer_broken(finnish)
    assert text_layer_broken(garbled)
    assert text_layer_broken(symbols)


def test_word_split_between_an_underline_and_a_strike():
    w = _words(["103101"])[0]
    under = dict(x0=w["x0"] - 0.5, x1=w["chars"][2][1] + 0.5, y0=10, y1=10.5)
    strike = dict(x0=w["chars"][3][0] - 0.5, x1=w["x1"] + 0.5, y0=5, y1=5.5)
    pieces = split_at_rule_ends([w], [under, strike])
    assert [p["text"] for p in pieces] == ["103", "101"]
    assert pieces[0]["glue_right"] and pieces[1]["glue_left"]


def test_no_split_where_a_single_line_ends_inside_a_word():
    w = _words(["poorer"])[0]
    table_rule = dict(x0=w["chars"][4][0] - 0.5, x1=w["x1"] + 300, y0=10, y1=10.5)
    assert [p["text"] for p in split_at_rule_ends([w], [table_rule])] == ["poorer"]


def test_no_split_where_an_underline_is_drawn_in_pieces():
    w = _words(["followed"])[0]
    a = dict(x0=w["x0"], x1=w["chars"][1][1] + 0.5, y0=10, y1=10.5)
    b = dict(x0=w["chars"][2][0] - 0.5, x1=w["x1"], y0=10, y1=10.5)
    assert [p["text"] for p in split_at_rule_ends([w], [a, b])] == ["followed"]


def test_no_split_when_an_underline_stops_one_letter_short():
    w = _words(["underline"])[0]
    under = dict(x0=w["x0"], x1=w["chars"][-2][1], y0=10, y1=10.5)
    assert [p["text"] for p in split_at_rule_ends([w], [under])] == ["underline"]


def test_glued_span_is_not_stretched_over_its_neighbour():
    md = "Appeals ........ 105103"
    sp = {"kind": "strike", "text": "103", "left": "Appeals 105", "right": "", "glue_left": True}
    assert mark_markdown(md, [sp]) == "Appeals ........ 105~~103~~"


def test_born_digital_pages_have_no_scan_regions():
    for f in sorted(os.listdir(DATA)):
        if f.startswith("c") and f.endswith(".pdf"):
            assert scan_regions(extract_page(os.path.join(DATA, f), 0)) == []


@pytest.mark.skipif(not os.path.exists(os.path.join(DATA, "scan.pdf")), reason="no scanned test page")
def test_scanned_page_is_one_region():
    pytest.importorskip("cv2")
    words, rules, wh, regions = page_words(os.path.join(DATA, "scan.pdf"), 0)
    assert regions and all(w.get("img") for w in words)
