"""Scanned-page evaluation, with shrike's own Tesseract or with word boxes from another OCR / parser.

    python3 eval/eval_scan_words.py --pdf_dir DIR [--words_dir DIR] [--split dev|test] [--model MODEL.json]

DIR holds the image-only PDFs from make_scan_pdfs.py; --words_dir holds one JSON per PDF (same name, .json), in any
format shrike.words.load reads (LiteParse JSON, or a list of {page, text, bbox} items). Scoring is rule-level on
ParseBench-2's strikeout / underline rules, as in eval_scans.py: a rule whose words are not among the words read
counts as a failure, so OCR quality is charged to the pipeline.
"""
import argparse
import collections
import glob
import json
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, HERE)
import pypdfium2 as pdfium                         # noqa: E402
from eval_pb2 import DATA, locate, toks            # noqa: E402
from shrike.detect import load_model, page_words   # noqa: E402
from shrike.features import page_features      # noqa: E402
from shrike.words import load as load_words    # noqa: E402

CFG = {}


def init(model, words_dir):
    CFG["model"], CFG["words_dir"] = load_model(model), words_dir


def run(pdf):
    sub, case = os.path.basename(pdf).split("__", 1)
    orig = os.path.join(DATA, sub, case)
    doc = pdfium.PdfDocument(orig); real = doc[0].get_textpage().count_chars() < 20; doc.close()
    items = None
    if CFG["words_dir"]:
        f = os.path.join(CFG["words_dir"], os.path.basename(pdf)[:-4] + ".json")
        try:
            items = load_words(f).get(0, [])
        except Exception:  # noqa: BLE001  (no output from that OCR: no words)
            items = []
    words, rules, wh, _ = page_words(pdf, 0, "auto", 200, "eng", items=items)
    preds = CFG["model"].predict(page_features(words, rules, wh)) if words else []
    ptoks, owner = [], []
    for i, w in enumerate(words):
        for t in toks(w["text"]):
            ptoks.append(t); owner.append(i)
    res = []
    for r in json.load(open(orig.replace(".pdf", ".test.json")))["test_rules"]:
        typ = r["type"]
        if typ == "present":
            continue
        k = 0 if "strikeout" in typ else 1
        idx = locate(ptoks, toks(r["text"]))
        if not idx:
            res.append((typ, None)); continue
        ws = sorted({owner[i] for i in idx})
        frac = sum(1 for i in ws if preds[i][k]) / len(ws)
        res.append((typ, frac >= 0.5 if typ in ("present_as_strikeout", "is_underline") else frac < 0.5))
    return real, res


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--pdf_dir", required=True)
    ap.add_argument("--words_dir")
    ap.add_argument("--model")
    ap.add_argument("--split", default="test", choices=["test", "dev", "all"])
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    pdfs = []
    for p in sorted(glob.glob(os.path.join(a.pdf_dir, "*.pdf"))):
        num = int(os.path.basename(p).split("__", 1)[1].split("-")[1])
        if (a.split == "test" and num % 2) or (a.split == "dev" and num % 2 == 0):
            continue
        pdfs.append(p)
    with Pool(a.procs, initializer=init, initargs=(a.model, a.words_dir)) as pool:
        out = pool.map(run, pdfs, chunksize=2)
    for name, want in (("real scans", True), ("simulated scans", False)):
        st = collections.defaultdict(lambda: [0, 0, 0])
        for real, res in out:
            if real != want:
                continue
            for typ, ok in res:
                s = st[typ]; s[1] += 1
                if ok is None:
                    s[2] += 1
                else:
                    s[0] += ok
        tp = sum(v[0] for v in st.values()); tn = sum(v[1] for v in st.values())
        print(f"== {name} ({a.split}): {tp}/{tn} rules pass = {100 * tp / max(tn, 1):.1f}%")
        for typ, (p, n, nf) in sorted(st.items()):
            print(f"   {typ:22s} {p}/{n} = {100 * p / max(n, 1):.1f}%   (text not found: {nf})")
