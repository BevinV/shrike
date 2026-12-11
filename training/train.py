"""Train the strikeout / underline classifiers on synthetic PDFs only.

    python3 train.py OUT.json PDF_DIR [PDF_DIR ...] [--procs 8] [--trees 200] [--leaves 15]

Labels come from the decoration colour codes (blue % 4: 1 strike, 2 underline, 0 other) of the rule each word is
paired with, using exactly the pairing used at inference. Only words with a candidate rule in a slot train that
slot's model (others are never marked). 10% of documents are held out for a synthetic validation report;
ParseBench-2 is not used here at all.
"""
import argparse
import glob
import json
import os
import random
import sys
from multiprocessing import Pool

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from shrike.extract import extract              # noqa: E402
from shrike.features import NAMES, page_features  # noqa: E402

S_PRESENT, U_PRESENT = NAMES.index("s_present"), NAMES.index("u_present")


def one(pdf):
    try:
        words, rules, wh = extract(pdf, 0)
        for r in rules:   # read the label, then erase it from the colour so no feature can see it
            r["code"] = r["color"][2] % 4
            r["color"] = (r["color"][0], r["color"][1], r["color"][2] - r["code"])
        X, chosen = page_features(words, rules, wh, with_rules=True)
    except Exception:  # noqa: BLE001
        return []
    rows = []
    for x, ch in zip(X, chosen):
        if x[S_PRESENT] == 0 and x[U_PRESENT] == 0:
            continue
        ys = 1 if (ch["s"] is not None and ch["s"]["code"] == 1) else 0
        yu = 1 if (ch["u"] is not None and ch["u"]["code"] == 2) else 0
        rows.append((x, ys, yu))
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("dirs", nargs="+")
    ap.add_argument("--procs", type=int, default=8)
    ap.add_argument("--trees", type=int, default=200)
    ap.add_argument("--leaves", type=int, default=15)
    ap.add_argument("--image_rows", nargs="*", default=[], help="npz files from training/scan_rows.py (image path)")
    a = ap.parse_args()
    pdfs = sorted(p for d in a.dirs for p in glob.glob(os.path.join(d, "*.pdf")))
    random.Random(0).shuffle(pdfs)
    nval = max(1, len(pdfs) // 10)
    with Pool(a.procs) as pool:
        per_doc = pool.map(one, pdfs, chunksize=8)
    tr = [r for d in per_doc[nval:] for r in d]
    va = [r for d in per_doc[:nval] for r in d]
    import numpy as np
    for f in a.image_rows:   # image-path rows: same 10% document-level hold-out
        z = np.load(f); ndoc = int(z["doc"].max()) + 1 if len(z["doc"]) else 0
        held = z["doc"] < max(1, ndoc // 10)
        for x, ys, yu, h in zip(z["X"], z["ys"], z["yu"], held):
            (va if h else tr).append((list(x), int(ys), int(yu)))
        print(f"  + image rows {f}: {len(z['X'])}")
    print(f"{len(pdfs)} PDFs; train words {len(tr)}, val words {len(va)}")
    import lightgbm as lgb
    import numpy as np
    from shrike.model import from_lightgbm
    boosters, thr = {}, {}
    for k, name, pres in ((1, "strike", S_PRESENT), (2, "under", U_PRESENT)):
        Xt = np.array([r[0] for r in tr if r[0][pres] > 0]); yt = np.array([r[k] for r in tr if r[0][pres] > 0])
        Xv = np.array([r[0] for r in va if r[0][pres] > 0]); yv = np.array([r[k] for r in va if r[0][pres] > 0])
        print(f"  {name}: train {len(yt)} ({yt.mean():.2f} positive), val {len(yv)}")
        b = lgb.train(dict(objective="binary", num_leaves=a.leaves, learning_rate=0.08, min_data_in_leaf=40,
                           feature_fraction=0.9, bagging_fraction=0.9, bagging_freq=1, lambda_l2=1.0, verbose=-1, seed=0),
                      lgb.Dataset(Xt, yt, feature_name=NAMES), num_boost_round=a.trees)
        pv = b.predict(Xv)
        best = max(((t, ((pv >= t) == yv).mean()) for t in [x / 20 for x in range(4, 17)]), key=lambda z: z[1])
        tp = ((pv >= 0.5) & (yv == 1)).sum(); fp = ((pv >= 0.5) & (yv == 0)).sum(); fn = ((pv < 0.5) & (yv == 1)).sum()
        print(f"  {name}: val acc@0.5 {((pv >= 0.5) == yv).mean():.4f}  P {tp / max(tp + fp, 1):.3f} R {tp / max(tp + fn, 1):.3f}")
        boosters[name], thr[name] = b, 0.5
        imp = sorted(zip(b.feature_importance("gain"), NAMES), reverse=True)[:8]
        print("   top features:", [f"{n}:{g:.0f}" for g, n in imp])
    model = from_lightgbm(boosters["strike"], boosters["under"], thr["strike"], thr["under"],
                          meta={"train_pdfs": len(pdfs) - nval, "dirs": [os.path.basename(os.path.normpath(x)) for x in a.dirs], "trees": a.trees, "leaves": a.leaves})
    json.dump(model, open(a.out, "w"))
    print("saved", a.out, f"{os.path.getsize(a.out) / 1024:.0f} KB")


if __name__ == "__main__":
    main()
