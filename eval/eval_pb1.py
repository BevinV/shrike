"""Independent check on ParseBench-1's text_formatting rules (is_strikeout / is_underline), whose documents are
not ParseBench-2's strikeout / underline pages used during development.

    python3 eval/eval_pb1.py --rules text_formatting.jsonl [--model MODEL.json] [--procs 8]

text_formatting.jsonl comes from the llamaindex/ParseBench dataset; the PDFs are its docs/text/ files (the same
files as ParseBench-2's text subset, found via $PB2_DATA/text). The rules are positives only, so this measures
recall: a rule passes when at least half of its words are predicted with that mark, in any occurrence of the text
on the page (as ParseBench-1's own check asks whether the text appears marked anywhere). ParseBench-1 counts
hyperlink underlines as underlines; shrike follows ParseBench-2, where they are not, so those rules (words on a
link annotation) are reported on a line of their own. Every page goes
through shrike.detect's routing (text layer, or OCR for scans); rules whose text is not found count as failures.
"""
import argparse
import collections
import json
import os
import sys
from multiprocessing import Pool

os.environ.setdefault("OMP_THREAD_LIMIT", "1")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import pypdfium2 as pdfium                                  # noqa: E402
import re                                                   # noqa: E402
from eval_pb2 import DATA, locate                           # noqa: E402

_TOK = re.compile(r"[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff66-\uff9f]|[^\W\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff66-\uff9f]+", re.U)


def toks(s):
    """Word tokens, with CJK split into single characters (no spaces between words there, and line breaks would
    otherwise split the page's runs differently from the rule's)."""
    return [t.lower() for t in _TOK.findall(s)]
from shrike.detect import load_model, page_words          # noqa: E402
from shrike.features import page_features               # noqa: E402

MODEL = None
MODE = "auto"
WORDS_DIR = None


def init(path, mode="auto", words_dir=None):
    global MODEL, MODE, WORDS_DIR
    MODEL, MODE, WORDS_DIR = load_model(path), mode, words_dir


def run(item):
    pdf, rules = item
    n = len(pdfium.PdfDocument(pdf))
    ptoks, marks, links, modes = [], [], [], set()
    ext = None
    if WORDS_DIR:
        from shrike.words import load as load_words
        f = os.path.join(WORDS_DIR, os.path.basename(pdf)[:-4] + ".json")
        try:
            ext = load_words(f)
        except Exception:  # noqa: BLE001
            ext = {}
    for i in range(n):
        words, rules_, wh, regions = page_words(pdf, i, MODE, 200, "eng", items=None if ext is None else ext.get(i, []))
        modes.add("image" if regions else "text")
        if not words:
            continue
        preds = MODEL.predict(page_features(words, rules_, wh))
        for w, p in zip(words, preds):
            for t in toks(w["text"]):
                ptoks.append(t); marks.append(p); links.append(bool(w.get("link")))
    out = []
    for typ, text in rules:
        k = 0 if typ == "is_strikeout" else 1
        rt = toks(text)
        # like ParseBench-1's check ("this text is marked"), any exact occurrence on the page counts
        occ = [list(range(i, i + len(rt))) for i in range(len(ptoks) - len(rt) + 1) if rt and ptoks[i:i + len(rt)] == rt]
        if len(occ) > 1:
            best = max(occ, key=lambda ix: sum(1 for j in ix if marks[j][0 if typ == "is_strikeout" else 1]))
            idx = best
        else:
            idx = occ[0] if occ else locate(ptoks, rt)
        if not idx:
            out.append((typ, None, False)); continue
        link = typ == "is_underline" and sum(1 for j in idx if links[j]) >= 0.5 * len(idx)
        out.append((typ, sum(1 for j in idx if marks[j][k]) / len(idx) >= 0.5, link))
    return os.path.basename(pdf), "image" if "image" in modes else "text", out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", required=True)
    ap.add_argument("--model")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--per_doc", action="store_true", help="also list documents by number of missed rules")
    ap.add_argument("--mode", default="auto", choices=["auto", "text", "image"])
    ap.add_argument("--words_dir", help="one JSON of words per PDF (same name, .json) from your own OCR / parser")
    a = ap.parse_args()
    by = collections.defaultdict(list)
    for line in open(a.rules):
        r = json.loads(line)
        if r["type"] in ("is_strikeout", "is_underline"):
            by[os.path.join(DATA, "text", os.path.basename(r["pdf"]))].append((r["type"], json.loads(r["rule"])["text"]))
    with Pool(a.procs, initializer=init, initargs=(a.model, a.mode, a.words_dir)) as pool:
        res = pool.map(run, sorted(by.items()), chunksize=1)
    if a.per_doc:
        rows = sorted(((sum(o[1] is not True and not o[2] for o in out), name, mode, out) for name, mode, out in res), reverse=True)
        for miss, name, mode, out in rows[:25]:
            nf = sum(o[1] is None for o in out); ln = sum(bool(o[2]) for o in out)
            print(f"{name[:46]:46s} {mode:5s} missed {miss:3d} (text not found {nf:3d})  link rules {ln:3d} / {len(out)}")
    for label, want in (("all documents", None), ("text-layer documents", "text"), ("documents with OCR regions", "image")):
        st = collections.defaultdict(lambda: [0, 0, 0]); ndoc = 0
        for _, mode, out in res:
            if want and mode != want:
                continue
            ndoc += 1
            for typ, ok, link in out:
                if link:
                    typ = "is_underline (hyperlink)"
                s = st[typ]; s[1] += 1
                if ok is None:
                    s[2] += 1
                else:
                    s[0] += ok
        print(f"== {label} ({ndoc} docs)")
        for typ, (p, n, nf) in sorted(st.items()):
            print(f"   {typ:26s} {p}/{n} = {100 * p / max(n, 1):.1f}%   (text not found: {nf})")


if __name__ == "__main__":
    main()
