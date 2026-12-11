"""Image-only PDFs of ParseBench-2 strikeout / underline pages, degraded like scans, so that shrike and any
OCR / parser read exactly the same pixels (used with eval_scan_words.py).

    python3 eval/make_scan_pdfs.py OUT_DIR [--split dev|test|all]

Pages that are already scans are copied as they are; every other page is rendered at 200 dpi, degraded with the
fixed seed eval_scans.py uses (blur, noise, JPEG, skew, speckle) and stored as a JPEG on a page of the same size.
"""
import argparse
import glob
import os
import random
import shutil
import sys
import tempfile
from multiprocessing import Pool

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "..")); sys.path.insert(0, os.path.join(HERE, "..", "training")); sys.path.insert(0, HERE)
import pypdfium2 as pdfium                    # noqa: E402
from PIL import Image                         # noqa: E402
from eval_pb2 import DATA                     # noqa: E402
from scanify import degrade                   # noqa: E402
from shrike.scan import render            # noqa: E402

OUT = None


def one(f):
    pdf = f.replace(".test.json", ".pdf")
    sub = os.path.basename(os.path.dirname(f))
    dst = os.path.join(OUT, f"{sub}__{os.path.basename(pdf)}")
    doc = pdfium.PdfDocument(pdf)
    real = doc[0].get_textpage().count_chars() < 20
    doc.close()
    if real:
        shutil.copy(pdf, dst)
        return dst
    img, (W, H) = render(pdf, 0, 200)
    img = degrade(img, random.Random(int(os.path.basename(f).split("-")[1])))
    with tempfile.NamedTemporaryFile(suffix=".jpg") as t:
        Image.fromarray(img).save(t.name, quality=92)
        out = pdfium.PdfDocument.new()
        page = out.new_page(W, H)
        im = pdfium.PdfImage.new(out)
        im.load_jpeg(t.name)
        im.set_matrix(pdfium.PdfMatrix().scale(W, H))
        page.insert_obj(im)
        page.gen_content()
        out.save(dst)
    return dst


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--split", default="all", choices=["dev", "test", "all"])
    a = ap.parse_args()
    OUT = a.out
    os.makedirs(a.out, exist_ok=True)
    fs = []
    for sub in ("strikeout", "underline"):
        for f in sorted(glob.glob(f"{DATA}/{sub}/*.test.json")):
            num = int(os.path.basename(f).split("-")[1])
            if (a.split == "test" and num % 2) or (a.split == "dev" and num % 2 == 0):
                continue
            fs.append(f)
    with Pool(8) as pool:
        print(len(pool.map(one, fs)), "PDFs ->", a.out)
