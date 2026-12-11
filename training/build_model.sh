#!/bin/bash
# Rebuild the bundled model from scratch (about 1.5 h on 8 cores):
#   1. synthetic one-page PDFs rendered by headless Chrome (labels are coded in the decoration colours):
#        pdf      9,000 general pages (paragraphs, headings, tables, forms, rules; a quarter in tracked-changes layout)
#        pdf_acc  1,500 pages with financial-statement tables (sub/total rules and borders are negatives)
#        pdf_dbl  1,500 pages where some spans are both underlined and struck
#        pdf_leg  1,500 legislation-style pages (per-line underlines, line numbers, separator rules)
#   2. image-path rows: 2,500 of the general pages rendered, degraded like scans, strokes found and words read
#      by Tesseract
#      (scan_rows.py --words parser makes rows with OCR-like boxes from the PDF's own lines instead; tried for the
#      parser-words mode, it made that mode worse on ParseBench-2 dev, so the bundled model does not use it)
#   3. two LightGBM ensembles (strikeout, underline) exported to plain JSON
#
#   training/build_model.sh OUT.json [WORK_DIR]
# Needs: pip install -e .[scan,train] && playwright install chromium ; tesseract on PATH.
# PYTHON / GEN_PYTHON override the interpreters (GEN_PYTHON must have playwright).
set -euo pipefail
OUT=$1; WORK=${2:-data/build}
HERE=$(cd "$(dirname "$0")" && pwd)
PY=${PYTHON:-python3}; GEN=${GEN_PYTHON:-$PY}
mkdir -p "$WORK"
[ -f "$WORK/pdf/c008999.pdf" ] || "$GEN" "$HERE/gen_chrome.py" "$WORK/pdf" 9000 --seed 0 --procs 6
[ -f "$WORK/pdf_acc/c101499.pdf" ] || ACCOUNTS=1 TRACK_SHARE=0 "$GEN" "$HERE/gen_chrome.py" "$WORK/pdf_acc" 1500 --seed 100000 --procs 6
[ -f "$WORK/pdf_dbl/c201499.pdf" ] || DOUBLE=1 TRACK_SHARE=0.5 "$GEN" "$HERE/gen_chrome.py" "$WORK/pdf_dbl" 1500 --seed 200000 --procs 6
[ -f "$WORK/pdf_leg/c301499.pdf" ] || LEGAL=1 "$GEN" "$HERE/gen_chrome.py" "$WORK/pdf_leg" 1500 --seed 300000 --procs 6
[ -f "$WORK/scan_rows.npz" ] || "$PY" "$HERE/scan_rows.py" "$WORK/scan_rows.npz" "$WORK/pdf" --n 2500 --procs 8 --seed 0
"$PY" "$HERE/train.py" "$OUT" "$WORK/pdf" "$WORK/pdf_acc" "$WORK/pdf_dbl" "$WORK/pdf_leg" --procs 8 --image_rows "$WORK/scan_rows.npz"
