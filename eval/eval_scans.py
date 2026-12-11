"""Scanned-page evaluation on ParseBench-2 strikeout / underline rules.

    python3 eval_scans.py --model MODEL.json [--split test|dev|all] [--real-only]

Two sets:
  real       the pages that are already images (no text layer): 3 strikeout + 3 underline.
  simulated  every other page of the split, rendered to an image (200 dpi), degraded like a scan with a fixed seed,
             and run through the image path only (strokes from pixels, words from Tesseract, no text layer at all).
Scoring is rule-level, as in eval_pb2.py. A rule whose words cannot be found among the OCR words counts as a
failure (reported separately), so OCR errors are charged to this pipeline.
"""
import argparse
import glob
import json
import os
import random
import sys
from multiprocessing import Pool

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE); sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, os.path.join(HERE, "..", "training"))
from eval_pb2 import DATA, locate, toks          # noqa: E402
from shrike.features import page_features    # noqa: E402
from shrike.model import Model               # noqa: E402
from shrike.scan import page_from_image, render   # noqa: E402
from scanify import degrade                      # noqa: E402

M = None


def init(path):
    global M
    M = Model.load(path)


def run(item):
    f, real = item
    d = json.load(open(f)); pdf = f.replace(".test.json", ".pdf")
    img, wh = render(pdf, 0, 200)
    if not real:
        img = degrade(img, random.Random(int(os.path.basename(f).split("-")[1])))
    words, rules = page_from_image(img, wh, 200)
    preds = M.predict(page_features(words, rules, wh)) if words else []
    ptoks, owner = [], []
    for i, w in enumerate(words):
        for t in toks(w["text"]):
            ptoks.append(t); owner.append(i)
    res = []
    for r in d["test_rules"]:
        typ = r["type"]
        if typ == "present":
            continue
        k = 0 if "strikeout" in typ else 1
        positive = typ in ("present_as_strikeout", "is_underline")
        idx = locate(ptoks, toks(r["text"]))
        if not idx:
            res.append((typ, None)); continue
        ws = sorted({owner[i] for i in idx})
        frac = sum(1 for i in ws if preds[i][k]) / len(ws)
        res.append((typ, frac >= 0.5 if positive else frac < 0.5))
    return real, res


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model", required=True)
    ap.add_argument("--split", default="test", choices=["test", "dev", "all"])
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    items = []
    for sub in ("strikeout", "underline"):
        for f in sorted(glob.glob(f"{DATA}/{sub}/*.test.json")):
            num = int(os.path.basename(f).split("-")[1])
            pdf = f.replace(".test.json", ".pdf")
            import pypdfium2 as pdfium
            doc = pdfium.PdfDocument(pdf); real = doc[0].get_textpage().count_chars() < 20; doc.close()
            if not real and ((a.split == "test" and num % 2) or (a.split == "dev" and num % 2 == 0)):
                continue
            items.append((f, real))
    with Pool(a.procs, initializer=init, initargs=(a.model,)) as pool:
        out = pool.map(run, items, chunksize=2)
    for name, want in (("real scans", True), ("simulated scans", False)):
        stats = {}
        for real, res in out:
            if real != want:
                continue
            for typ, ok in res:
                st = stats.setdefault(typ, [0, 0, 0]); st[1] += 1
                if ok is None:
                    st[2] += 1
                else:
                    st[0] += ok
        tp = sum(v[0] for v in stats.values()); tn = sum(v[1] for v in stats.values())
        print(f"== {name} ({a.split}): {tp}/{tn} rules pass = {100 * tp / max(tn, 1):.1f}%")
        for typ, (p, n, nf) in sorted(stats.items()):
            print(f"   {typ:22s} {p}/{n} = {100 * p / max(n, 1):.1f}%   (text not found in OCR: {nf})")


if __name__ == "__main__":
    main()
