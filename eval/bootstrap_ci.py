"""95% bootstrap confidence intervals (resampling documents) for formatting_v2 on one half of ParseBench-2.

    python3 eval/bootstrap_ci.py PARSEBENCH_OUTPUT_DIR PIPELINE [--split test] [--n 2000]
"""
import argparse
import json
import os
import random
import re


def doc_scores(root, pipe, sub, split):
    base = os.path.join(root, "parsebench-2") if os.path.isdir(os.path.join(root, "parsebench-2")) else root
    r = json.load(open(os.path.join(base, sub, pipe, "_evaluation_report.json")))
    ex = r["per_example_results"]; ex = ex if isinstance(ex, list) else list(ex.values())
    out = []
    for e in ex:
        m = re.search(r"(\d{4})", e["example_id"].split("/")[-1])
        s = "dev" if (m and int(m.group(1)) % 2 == 1) else "test"
        if split in (s, "all"):
            out += [mt["value"] for mt in e["metrics"] if mt["metric_name"] == "formatting_v2"]
    return out


def ci(v, n, seed=0):
    rnd = random.Random(seed)
    means = sorted(sum(rnd.choice(v) for _ in v) / len(v) for _ in range(n))
    return 100 * sum(v) / len(v), 100 * means[int(0.025 * n)], 100 * means[int(0.975 * n) - 1]


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("root"); ap.add_argument("pipe")
    ap.add_argument("--split", default="test"); ap.add_argument("--n", type=int, default=2000)
    a = ap.parse_args()
    for sub in ("strikeout", "underline"):
        v = doc_scores(a.root, a.pipe, sub, a.split)
        m, lo, hi = ci(v, a.n)
        print(f"{sub:10s} {a.split} {m:5.1f}  95% CI {lo:5.1f}-{hi:5.1f}  (docs {len(v)})")
