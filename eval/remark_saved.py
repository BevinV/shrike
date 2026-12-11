"""Add shrike marks to ANY parser's saved ParseBench-2 results and re-score them with parse-bench (no re-inference).

    python3 remark_saved.py PIPELINE SPANS.json OUT_DIR [--subsets text,headings,strikeout,underline]

Copies output/parsebench-2/<subset>/<PIPELINE>/ result files into OUT_DIR/parsebench-2/<subset>/<PIPELINE>_shrike/,
wraps the detected spans in each page's Markdown (output.pages[].markdown and output.markdown), then runs
`parse-bench run <PIPELINE>_shrike --skip_inference` on those subsets. The parser's text is untouched apart
from the inserted ~~ / <s> / <u> marks.
"""
import argparse
import glob
import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
from shrike.apply import mark_markdown  # noqa: E402

PB = os.environ.get("PARSEBENCH_DIR", os.path.expanduser("~/parsebench"))   # a parse-bench checkout with its venv/

ap = argparse.ArgumentParser()
ap.add_argument("pipeline")
ap.add_argument("spans")
ap.add_argument("out")
ap.add_argument("--subsets", default="text,headings,strikeout,underline")
ap.add_argument("--keep_marks", action="store_true", help="keep the parser's own marks (default: replace them)")
a = ap.parse_args()
a.out = os.path.abspath(a.out)
spans = json.load(open(a.spans))
new = a.pipeline + "_shrike"
n = 0
for sub in a.subsets.split(","):
    src = os.path.join(PB, "output/parsebench-2", sub, a.pipeline)
    for f in glob.glob(os.path.join(src, "**", "*.result.json"), recursive=True):
        d = json.load(open(f))
        name = os.path.basename(f)[: -len(".result.json")]
        sp = [s if isinstance(s, dict) else tuple(s) for s in spans.get(f"{sub}/{name}.pdf", [])]
        o = d["output"]
        # mark every Markdown field in place; never rebuild one from another (parsers fill them differently)
        for p in o.get("pages") or []:
            p["markdown"] = mark_markdown(p.get("markdown") or "", sp, replace=not a.keep_marks)
        o["markdown"] = mark_markdown(o.get("markdown") or "", sp, replace=not a.keep_marks)
        for lp in o.get("layout_pages") or []:
            lp["md"] = mark_markdown(lp.get("md") or "", sp, replace=not a.keep_marks)
        d["pipeline_name"] = new; o["pipeline_name"] = new
        rel = os.path.relpath(f, src)
        dst = os.path.join(a.out, "parsebench-2", sub, new, rel)
        os.makedirs(os.path.dirname(dst), exist_ok=True)
        json.dump(d, open(dst, "w"), ensure_ascii=False)
        n += 1
print(f"{n} result files re-marked -> {a.out}")
# register the new pipeline name (copy of the original's spec) and evaluate only
wrapper = os.path.join(a.out, "_cli.py")
open(wrapper, "w").write(f'''import sys
import importlib
sys.path.insert(0, {PB!r})
for _m in {[m for m in os.environ.get('PARSEBENCH_EXTRA_IMPORTS', '').split(',') if m]!r}:
    importlib.import_module(_m)   # modules that register extra pipelines
from parse_bench.inference.pipelines import get_pipeline
from parse_bench.extensions import register_pipeline
from parse_bench.schemas.pipeline import PipelineSpec
base = get_pipeline({a.pipeline!r})
register_pipeline(PipelineSpec(pipeline_name={new!r}, provider_name=base.provider_name, product_type=base.product_type, config=dict(base.config)))
from parse_bench.cli import main
sys.exit(main())
''')
env = dict(os.environ, HF_HOME=os.path.join(PB, "hf_home"), HF_HUB_OFFLINE="1")
cmd = [os.path.join(PB, "venv/bin/python"), wrapper, "run", new, "--dataset", "parsebench-2", "--group", a.subsets,
       "--skip_inference", "True", "--open_report", "False", "--output_dir", a.out]
r = subprocess.run(cmd, cwd=PB, env=env, capture_output=True, text=True)
open(os.path.join(a.out, "eval.log"), "w").write(r.stdout + r.stderr)
print("evaluation exit", r.returncode)
