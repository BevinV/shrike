"""Precompute detected strike/underline spans for ParseBench-2 documents (formatting subsets), to be added to any
parser's saved Markdown by remark_saved.py.

    python3 eval/pb2_spans.py OUT.json [--model MODEL.json] [--subsets text,headings,strikeout,underline] [--procs 8]
"""
import argparse
import glob
import json
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import shrike  # noqa: E402

DATA = os.environ.get("PB2_DATA", os.path.expanduser("~/parsebench/data_parsebench-2"))
MODEL = None


def init(path):
    global MODEL
    MODEL = shrike.load_model(path)


def one(pdf):
    try:
        return os.path.relpath(pdf, DATA), shrike.detect(pdf, model=MODEL), False
    except Exception:  # noqa: BLE001
        return os.path.relpath(pdf, DATA), [], True


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--model")
    ap.add_argument("--subsets", default="text,headings,strikeout,underline")
    ap.add_argument("--procs", type=int, default=8)
    a = ap.parse_args()
    pdfs = [p for sub in a.subsets.split(",") for p in sorted(glob.glob(f"{DATA}/{sub}/*.pdf"))]
    with Pool(a.procs, initializer=init, initargs=(a.model,)) as pool:
        out = pool.map(one, pdfs, chunksize=2)
    res = {rel: spans for rel, spans, _ in out}
    json.dump(res, open(a.out, "w"), ensure_ascii=False)
    print(f"{len(res)} docs, {sum(len(v) for v in res.values())} spans, {sum(e for *_, e in out)} errors -> {a.out}")
