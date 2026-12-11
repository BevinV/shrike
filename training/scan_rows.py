"""Training rows for the IMAGE path from synthetic PDFs: render, degrade, find strokes and words exactly as on a
real scan, and label each image stroke by the colour-coded vector rule it lies on (that code is then erased).

    python3 training/scan_rows.py OUT.npz PDF_DIR [PDF_DIR ...] [--n 3000] [--procs 8] [--words tesseract|parser]

--words tesseract  words from shrike's own OCR (Tesseract on the page with the strokes erased)
--words parser     words as another OCR / parser would hand them over (shrike.words): the PDF's own text lines,
                   rotated with the page and given OCR-like boxes (a line pitch tall, ragged ends), as whole lines on
                   half the pages and as single words on the other half
"""
import argparse, glob, os, random, sys, zlib
from multiprocessing import Pool
import numpy as np
os.environ.setdefault("OMP_THREAD_LIMIT", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from shrike.extract import extract          # noqa: E402
from shrike.features import NAMES, page_features  # noqa: E402
from shrike.scan import render, page_from_image   # noqa: E402
from scanify import degrade                     # noqa: E402

S_PRESENT, U_PRESENT = NAMES.index("s_present"), NAMES.index("u_present")
WORDS = "tesseract"


def code_of(r, vec):
    """Code of the vector rule this image stroke lies on (largest horizontal overlap within 2 pt vertically)."""
    best, code = 0.0, 0
    cy = (r["y0"] + r["y1"]) / 2
    for v in vec:
        if abs((v["y0"] + v["y1"]) / 2 - cy) > 2.0:
            continue
        ov = min(r["x1"], v["x1"]) - max(r["x0"], v["x0"])
        if ov > best:
            best, code = ov, v["color"][2] % 4
    return code if best > 0.3 * (r["x1"] - r["x0"]) else 0


def parser_items(words_pdf, M, scale, rnd):
    """OCR-like items (points, y down) from the PDF's text-layer words, moved with the page's rotation."""
    by = {}
    for w in words_pdf:
        by.setdefault(w["line"], []).append(w)
    lines = rnd.random() < 0.5
    groups = list(by.values()) if lines else [[w] for w in words_pdf]
    items = []
    for g in groups:
        g = sorted(g, key=lambda w: w["x0"])
        x0, x1 = min(w["x0"] for w in g), max(w["x1"] for w in g)
        y0, y1 = min(w["y0"] for w in g), max(w["y1"] for w in g)
        h, cw = y1 - y0, (x1 - x0) / max(sum(len(w["text"]) for w in g), 1)
        y0 -= rnd.uniform(0, 0.3) * h; y1 += rnd.uniform(0, 0.3) * h          # a line pitch tall, or tight
        x0 += rnd.uniform(-0.5, 0.5) * cw; x1 += rnd.uniform(-0.5, 0.5) * cw  # ragged ends
        pts = np.array([[x0, y0, 1], [x1, y0, 1], [x0, y1, 1], [x1, y1, 1]]) * [scale, scale, 1]
        q = pts @ M.T / scale
        items.append(dict(text=" ".join(w["text"] for w in g), x0=q[:, 0].min(), x1=q[:, 0].max(),
                          y0=q[:, 1].min(), y1=q[:, 1].max()))
    return items


SEED = 0


def one(pdf):
    key = os.path.basename(pdf) if SEED == 0 else f"{SEED}:{os.path.basename(pdf)}"
    rnd = random.Random(zlib.crc32(key.encode()))
    try:
        wpdf, vec, wh = extract(pdf, 0)
        dpi = rnd.choice([150, 200, 200, 300])
        img, wh = render(pdf, 0, dpi)
        img, M = degrade(img, rnd, return_matrix=True)
        items = parser_items(wpdf, M, dpi / 72.0, rnd) if WORDS == "parser" else None
        words, rules = page_from_image(img, wh, dpi, items=items)
        for r in rules:
            r["code"] = code_of(r, vec)
        X, chosen = page_features(words, rules, wh, with_rules=True)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for x, ch in zip(X, chosen):
        if x[S_PRESENT] == 0 and x[U_PRESENT] == 0:
            continue
        rows.append((x, int(ch["s"] is not None and ch["s"]["code"] == 1), int(ch["u"] is not None and ch["u"]["code"] == 2)))
    return rows


if __name__ == "__main__":
    ap = argparse.ArgumentParser(); ap.add_argument("out"); ap.add_argument("dirs", nargs="+")
    ap.add_argument("--n", type=int, default=3000); ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--words", default="tesseract", choices=["tesseract", "parser"])
    ap.add_argument("--seed", type=int, default=0, help="0 = the bundled model's rows; others pick other pages and "
                                                          "other render/degrade settings")
    a = ap.parse_args()
    WORDS, SEED = a.words, a.seed
    pdfs = sorted(p for d in a.dirs for p in glob.glob(os.path.join(d, "*.pdf")))
    random.Random(1 if a.seed == 0 else 1000 + a.seed).shuffle(pdfs); pdfs = pdfs[:a.n]
    if a.words == "parser":
        pdfs = pdfs[::-1]          # mostly other pages than the Tesseract rows
    with Pool(a.procs) as pool:
        per = pool.map(one, pdfs, chunksize=4)
    X = np.array([r[0] for d in per for r in d], np.float32); ys = np.array([r[1] for d in per for r in d]); yu = np.array([r[2] for d in per for r in d])
    doc = np.array([i for i, d in enumerate(per) for _ in d])
    np.savez_compressed(a.out, X=X, ys=ys, yu=yu, doc=doc)
    print(f"{len(pdfs)} pages -> {len(X)} rows (strike pos {ys.sum()}, under pos {yu.sum()}) -> {a.out}")
