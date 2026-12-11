"""Standalone evaluation on ParseBench-2's strikeout and underline subsets (held out: never used for training).

    python3 eval_pb2.py [--model MODEL.json] [--subset strikeout|underline|both] [--show N]

For each rule: present_as_strikeout / is_underline pass when the rule's words are found on the page and most of them
are predicted struck / underlined; is_not_strikeout / is_not_underline pass when found and NOT marked. 'present'
rules are skipped (they test text, not formatting). A rule whose text cannot be located counts as a failure, and the
number of those is reported separately.
"""
import argparse
import difflib
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from shrike.extract import extract            # noqa: E402
from shrike.features import baseline, page_features  # noqa: E402

DATA = os.environ.get("PB2_DATA", os.path.expanduser("~/parsebench/data_parsebench-2"))
TOK = re.compile(r"\w+", re.U)


def toks(s):
    return [t.lower() for t in TOK.findall(s)]


def locate(page_tokens, rule_tokens):
    """Indices into page_tokens best matching rule_tokens (difflib blocks), or [] if under half matched."""
    if not rule_tokens:
        return []
    sm = difflib.SequenceMatcher(None, page_tokens, rule_tokens, autojunk=False)
    best, idx = 0, []
    # try anchoring on each matching block and extend greedily
    for blk in sm.get_matching_blocks():
        if blk.size == 0:
            continue
        start = blk.a - blk.b
        lo, hi = max(0, start - 2), min(len(page_tokens), start + len(rule_tokens) + 2)
        sm2 = difflib.SequenceMatcher(None, page_tokens[lo:hi], rule_tokens, autojunk=False)
        got = [lo + b.a + k for b in sm2.get_matching_blocks() for k in range(b.size)]
        if len(got) > best:
            best, idx = len(got), got
    return idx if best >= 0.5 * len(rule_tokens) else []


def predict_page(pdf, model=None):
    words, rules, wh = extract(pdf, 0)
    X = page_features(words, rules, wh)
    if model is None:
        preds = [baseline(v) for v in X]
    else:
        preds = model.predict(X)
    # token stream with a word index per token
    page_tokens, owner = [], []
    for i, w in enumerate(words):
        for t in toks(w["text"]):
            page_tokens.append(t); owner.append(i)
    return words, preds, page_tokens, owner


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--model")
    ap.add_argument("--subset", default="both")
    ap.add_argument("--show", type=int, default=0)
    ap.add_argument("--split", default="all", choices=["all", "dev", "test"], help="dev = odd case numbers, test = even")
    a = ap.parse_args()
    model = None
    if a.model:
        from shrike.model import Model
        model = Model.load(a.model)
    subsets = ["strikeout", "underline"] if a.subset == "both" else [a.subset]
    for sub in subsets:
        stats = {}
        shown = 0
        for f in sorted(glob.glob(f"{DATA}/{sub}/*.test.json")):
            num = int(os.path.basename(f).split("-")[1])
            if (a.split == "dev" and num % 2 == 0) or (a.split == "test" and num % 2 == 1):
                continue
            d = json.load(open(f))
            pdf = f.replace(".test.json", ".pdf")
            try:
                words, preds, ptoks, owner = predict_page(pdf, model)
            except Exception as e:  # noqa: BLE001
                print("ERR", f, e); continue
            for r in d["test_rules"]:
                typ = r["type"]
                if typ == "present":
                    continue
                k = 0 if "strikeout" in typ else 1
                positive = typ in ("present_as_strikeout", "is_underline")
                idx = locate(ptoks, toks(r["text"]))
                st = stats.setdefault(typ, [0, 0, 0])   # passed, total, not found
                st[1] += 1
                if not idx:
                    st[2] += 1; continue
                ws = sorted({owner[i] for i in idx})
                frac = sum(1 for i in ws if preds[i][k]) / len(ws)
                ok = frac >= 0.5 if positive else frac < 0.5
                st[0] += ok
                if not ok and shown < a.show:
                    shown += 1
                    print(f"  FAIL {typ:20s} {os.path.basename(pdf)[:24]} frac={frac:.2f} text={r['text'][:60]!r} tags={[t for t in r.get('tags', []) if t not in ('visually-reviewed', 'bigbag-mined')]}")
        tot_p = sum(v[0] for v in stats.values()); tot_n = sum(v[1] for v in stats.values())
        print(f"== {sub}: {tot_p}/{tot_n} rules pass = {100 * tot_p / max(tot_n, 1):.1f}%")
        for typ, (p, n, nf) in stats.items():
            print(f"   {typ:22s} {p}/{n} = {100 * p / max(n, 1):.1f}%   (text not located: {nf})")


if __name__ == "__main__":
    main()
