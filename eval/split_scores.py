"""formatting_v2 per subset, overall and split into dev (odd case numbers) / test (even), plus word-level P/R.

    python3 split_scores.py PARSEBENCH_OUTPUT_DIR PIPELINE
"""
import json
import os
import re
import sys

root = sys.argv[1]
pipe = sys.argv[2]
base = os.path.join(root, "parsebench-2") if os.path.isdir(os.path.join(root, "parsebench-2")) else root
for sub in ("text", "headings", "strikeout", "underline"):
    f = os.path.join(base, sub, pipe, "_evaluation_report.json")
    if not os.path.exists(f):
        print(sub, "missing"); continue
    r = json.load(open(f))
    ex = r["per_example_results"]; ex = ex if isinstance(ex, list) else list(ex.values())
    vals = {"dev": [], "test": []}; dec = {"tp": 0, "fp": 0, "fn": 0}
    for e in ex:
        m = re.search(r"(\d{4})", e["example_id"].split("/")[-1])
        split = "dev" if (m and int(m.group(1)) % 2 == 1) else "test"
        for mt in e["metrics"]:
            if mt["metric_name"] == "formatting_v2":
                vals[split].append(mt["value"])
                d = ((mt.get("metadata") or {}).get("decoration") or {}).get(sub) or {}
                for k in dec:
                    dec[k] += d.get(k, 0)
    allv = vals["dev"] + vals["test"]
    pr = ""
    if sub in ("strikeout", "underline"):
        pr = f"  word P {dec['tp'] / max(dec['tp'] + dec['fp'], 1):.3f} R {dec['tp'] / max(dec['tp'] + dec['fn'], 1):.3f}"
    print(f"{sub:10s} all {100 * sum(allv) / max(len(allv), 1):5.1f}  dev {100 * sum(vals['dev']) / max(len(vals['dev']), 1):5.1f}"
          f"  test {100 * sum(vals['test']) / max(len(vals['test']), 1):5.1f}  (n={len(allv)}){pr}")
