import json
import os
import shutil

import pytest

import shrike
from shrike.cli import main
from shrike.extract import extract
from shrike.features import page_features

DATA = os.path.join(os.path.dirname(__file__), "data")
PDFS = [os.path.join(DATA, f) for f in sorted(os.listdir(DATA)) if f.startswith("c") and f.endswith(".pdf")]   # born-digital


def truth(pdf):
    """Words the generator marked (labels are coded in the decoration colour: blue % 4, 1 strike, 2 underline)."""
    words, rules, wh = extract(pdf, 0)
    _, chosen = page_features(words, rules, wh, with_rules=True)
    s = {i for i, ch in enumerate(chosen) if ch["s"] is not None and ch["s"]["color"][2] % 4 == 1}
    u = {i for i, ch in enumerate(chosen) if ch["u"] is not None and ch["u"]["color"][2] % 4 == 2}
    return words, s, u


@pytest.mark.parametrize("pdf", PDFS)
def test_text_layer_spans_match_generator_labels(pdf):
    words, s, u = truth(pdf)
    spans = shrike.detect(pdf)
    assert spans and all(sp["source"] == "text" for sp in spans)
    got_s = sum(len(sp["text"].split()) for sp in spans if sp["kind"] == "strike")
    got_u = sum(len(sp["text"].split()) for sp in spans if sp["kind"] == "underline")
    assert abs(got_s - len(s)) <= max(2, 0.15 * len(s))
    assert abs(got_u - len(u)) <= max(2, 0.15 * len(u))


def test_cli_json(capsys):
    assert main(["detect", PDFS[0], "--json"]) == 0
    spans = json.loads(capsys.readouterr().out)
    assert {"page", "kind", "text", "bbox", "source"} <= set(spans[0])


@pytest.mark.skipif(shutil.which("tesseract") is None, reason="tesseract not installed")
def test_image_path_finds_strokes():
    pytest.importorskip("cv2"); pytest.importorskip("pytesseract")
    spans = shrike.detect(PDFS[0], mode="image")
    assert any(sp["kind"] == "strike" for sp in spans) and all(sp["source"] == "image" for sp in spans)


def test_image_files_are_read_as_scans(tmp_path):
    pytest.importorskip("cv2")
    from PIL import Image
    from shrike.scan import render
    img, _ = render(os.path.join(DATA, "scan.pdf"), 0, 150)
    p = tmp_path / "page.png"
    Image.fromarray(img).save(p, dpi=(150, 150))
    from shrike.detect import as_pdf, page_words
    words, rules, wh, regions = page_words(as_pdf(str(p)), 0)
    assert regions and rules and all(w.get("img") for w in words)


def test_page_out_of_range_is_a_clear_error():
    with pytest.raises(ValueError, match="out of range"):
        shrike.detect(PDFS[0], pages=[5])


def test_cli_page_out_of_range_exits_cleanly(capsys):
    with pytest.raises(SystemExit) as e:
        main(["detect", PDFS[0], "--pages", "9"])
    assert e.value.code == 2
    assert "asked for page 9" in capsys.readouterr().err
