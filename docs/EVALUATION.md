# shrike evaluation (version 0.2.0)

This page has every number behind the README, how each was produced, and what was looked at before release.

## Terms

- **ParseBench-2**: LlamaIndex's document-parsing benchmark ([dataset](https://huggingface.co/datasets/llamaindex/ParseBench-2), [paper](https://arxiv.org/abs/2611.17400)). Its formatting collections include 128 pages with strikethrough and 125 with underline. Runs here use dataset v2.11 and parse-bench 2.2.4.
- **Score**: the benchmark's own `formatting_v2` page score, averaged over pages. On these collections it is an F1 over decorated words with a penalty for severe errors. A parser that outputs no marks scores about 14 on strikeout and 20 on underline over all pages; the control pages with nothing to mark give it those points.
- **Dev and test halves**: cases with odd numbers are dev, even numbers are test. Every design choice and model selection was made on dev; the README reports test.
- **Checks** ("rules passed"): ParseBench-2 also lists per-phrase checks for these pages, such as "this phrase is struck" or "this phrase is not underlined". They are used for the rule-level and scan results.
- **Before → after**: each parser's saved output was scored as it is, then re-marked by shrike and scored again with `--skip_inference`. The parser's text is unchanged; only marks are added or removed.

## ParseBench-2, test half

| Parser | Strikeout | Underline | Text |
|---|---|---|---|
| Docling 2.157 | 12.7 → **90.7** (85.2–95.3) | 23.1 → **88.1** (80.1–94.8) | 83.0 → 83.7 |
| OpenDataLoader PDF 2.5.25 | 12.7 → **92.1** (87.1–96.1) | 23.1 → **86.8** (78.0–94.3) | 62.6 → 63.3 |
| MarkItDown 0.1.10 | 12.7 → **87.9** (80.8–93.7) | 23.1 → **89.5** (81.3–96.3) | 59.5 → 60.2 |
| Unstructured 0.27.39 (fast) | 12.7 → **84.5** (77.1–91.3) | 23.1 → **89.4** (81.1–96.1) | 58.9 → 59.5 |
| Indra OCR 1.2.0 | 12.1 → **91.1** (86.6–95.0) | 23.1 → **87.5** (79.4–94.5) | 84.3 → 85.1 |
| Marker 2.2.1 (fast mode) | 12.1 → **88.3** (82.1–92.9) | 22.6 → **86.7** (78.6–93.5) | 83.2 → 83.9 |
| Unstructured 0.27.39 (hi_res) | 12.7 → **76.9** (67.6–85.5) | 23.1 → **88.3** (79.5–95.7) | 78.4 → 79.0 |
| PyMuPDF4LLM 2.2 | 81.4 → **91.7** (86.8–95.5) | 74.0 → **86.0** (77.6–93.4) | 78.1 → 78.6 |
| LiteParse 2.23 + Tesseract | 74.0 → **90.6** (85.2–95.3) | 61.6 → **89.0** (81.5–95.2) | 79.7 → 80.0 |
| LiteParse 2.23 + OCRia-nano 1.5.0 | 84.2 → **91.1** (85.7–95.5) | 54.8 → **89.9** (82.6–95.9) | 85.8 → 86.1 |

The test half has 63 strikeout and 52 underline documents. The brackets are 95% bootstrap intervals over documents (2,000 resamples, `eval/bootstrap_ci.py`). Text scores change by +0.3 to +0.8, though the parser's words themselves are not changed; headings scores do not change.

On Indra's output, the added marks have word-level precision 0.99 and recall 0.94 for strikeout, and precision 0.79 and recall 0.84 for underline (test half).

Before scores differ slightly between parsers that output no marks (12.1 against 12.7): on one control page, Indra's and Marker's text gets a partial score (0.64) instead of 1.0.

Since ParseBench-2's score only looks at the marks, every parser that marks nothing starts from about the same score. The after column therefore mostly measures shrike. The parser matters only where its text is too different from the page for a mark to be placed. It is not a ranking of the parsers.

### Dev half and all cases

| With shrike | Strikeout dev / all | Underline dev / all |
|---|---|---|
| Docling | 93.9 / 92.3 | 94.0 / 91.5 |
| OpenDataLoader | 91.0 / 91.6 | 94.0 / 91.0 |
| MarkItDown | 91.8 / 89.9 | 95.1 / 92.8 |
| Unstructured fast | 91.2 / 87.9 | 94.9 / 92.6 |
| Indra | 90.5 / 90.8 | 95.3 / 92.1 |
| Marker | 91.0 / 89.6 | 93.7 / 90.8 |
| Unstructured hi_res | 80.0 / 78.5 | 89.0 / 88.7 |
| PyMuPDF4LLM | 91.4 / 91.6 | 92.7 / 89.9 |
| LiteParse + Tesseract | 89.9 / 90.2 | 94.0 / 92.0 |
| LiteParse + OCRia-nano | 93.0 / 92.0 | 93.9 / 92.2 |

Underline is about 6 points higher on dev than on test. Strikeout is about the same. With Indra, 624 of the 628 wrongly marked underline words on the test half are in four financial-statement documents, where full-width row borders sit directly under rows of figures; case 288 alone has 459. Most missed underlines are in two contracts (cases 162 and 176). Two fixes were tried on dev and rejected there (see Disclosures).

### Published commercial results, for context

The ParseBench-2 paper (Table 21) gives these mean page scores on dataset v2.0, over all cases:

| Pipeline | Strikeout | Underline |
|---|---|---|
| Reducto r-1 | 95.5 | 94.6 |
| LlamaParse Agentic Plus | 94.5 | 92.4 |
| Claude Opus 5.5 | 93.7 | 36.0 |
| Datalab Balanced | 91.0 | 92.8 |
| Datalab Accurate | 89.4 | 93.0 |
| Gemini 4 argon (low) | 89.2 | 52.0 |
| LlamaParse Cost Effective | 78.1 | 91.7 |
| Mistral OCR 4.1 | 25.3 | 20.0 |
| Azure Document Intelligence (layout) | 13.9 | 20.0 |

These are not directly comparable with the shrike rows above. The dataset version differs (v2.0 against v2.11), and the "all cases" columns above include the dev half that shrike was tuned on.

### Parsers that mark formatting themselves

PyMuPDF4LLM and LiteParse write some strike and underline marks of their own, and many are wrong: their own underline word precision is 0.54–0.61. By default shrike removes the parser's marks, except underlines around links, and writes its own. With `--keep_marks` it only adds missing marks:

| Test half, after | Strikeout, replace / keep | Underline, replace / keep |
|---|---|---|
| PyMuPDF4LLM | 91.7 / 91.7 | **86.0** / 80.3 |
| LiteParse + Tesseract | **90.6** / 77.0 | **89.0** / 87.7 |
| LiteParse + OCRia-nano | **91.1** / 84.1 | **89.9** / 86.5 |

### How the parser outputs were produced

All parsers were run locally through parse-bench 2.2.4's own pipelines, with these exceptions:
- LiteParse was pinned to `--ocr-backend tesseract`, its documented default.
- Unstructured is the open-source library behind a local stand-in for its API (`eval/unstructured_serve.py`), since parse-bench's pipeline calls the hosted service.
- Docling's layout model labels many redlined pages as one large picture, and its default Markdown export then drops their text. It was exported with Docling's own `traverse_pictures=True` option (`eval/docling_serve.py`); nothing else was changed.

Failed documents count as failures both before and after. PyMuPDF4LLM failed on 17 of the 861 documents (15 in the text collection); Unstructured fast, Unstructured hi_res and Marker on 1 each.

### Variance between training runs

Models built by the same recipe, differing only in which random scan versions of the training pages they saw, now score within 0.3 points of each other on the dev half (with Indra: strikeout 90.5–90.6, underline 95.3–95.6). Over 1,044 pages they mark 0.5% of underlined words differently. In 0.1 this spread was several points on the test half. It came from a bug in the training-page generator and from table and leader lines, both fixed in 0.2.

### Rule level

On the test half, from the text layer: strikeout 61 of 63 checks pass (54/55 "is struck", 7/8 "is not struck") and underline 48 of 52 (36/40 "is underlined", 12/12 "is not underlined").

## Real redlines: Washington and Texas bills

Both legislatures publish each bill as a PDF and as HTML in which deletions are struck and additions underlined. That gives exact labels for real legislative redlines, including struck punctuation, mixed with statute links. `eval/eval_bills.py` matches the HTML's words to the PDF's words and scores word-level precision, recall and F1. It reads the first 8 pages of each bill, or all of a shorter one.

**Washington, the fresh test.** 60 bills from the 2025-26 session (`eval/wa2526_bills.txt`), 332 pages. Bill numbers were sampled at random with a fixed seed, and the first 60 whose text has both struck and underlined words were kept. The set was collected after 0.1 and scored once, for the final 0.2 model. 96.5% of the labelled words were matched to the PDF, and only matched words count.

| Washington bills (332 pages) | Strikeout P / R / F1 | Underline P / R / F1 |
|---|---|---|
| **shrike** (PDF) | **1.000 / 1.000 / 1.000** (5,304 words) | **1.000 / 0.999 / 1.000** (7,724 words) |
| LiteParse 2.23, its own marks | 0.968 / 0.720 / 0.826 | 0.948 / 0.665 / 0.782 |
| PyMuPDF4LLM 2.2, its own marks | 1.000 / 0.258 / 0.411 | 0.995 / 0.257 / 0.408 |
| shrike on the same pages as simulated scans | 1.000 / 0.748 / 0.856 | 0.999 / 0.560 / 0.718 |

**Texas, used during development.** 60 engrossed bills from the 2025 session, 283 pages (`eval/tx89_bills.txt`). They were the unseen test for 0.1 (shrike 0.1: F1 0.998 / 0.982). In 0.2 they were used to check changes, so they are no longer unseen. shrike 0.2 scores 1.000 strikeout and 0.994 underline, and 0.735 / 0.685 on simulated scans of the same pages (0.1: 0.740 / 0.525). PyMuPDF4LLM's own marks score 1.000 / 0.215 and LiteParse's 0.787 / 0.863.

Both sets come from legislatures with regular layouts, so they test real redlines well but not every document style.

## Scanned pages

ParseBench-2 has only six genuinely scanned pages in these collections, so the other test pages were also rendered to images, degraded like a scan (blur, noise, JPEG, skew) and read by the OCR path alone, with no text layer (`eval/eval_scans.py`).

| Test half | Checks passed |
|---|---|
| Real scans | 4 / 6 (is struck 3/3, is underlined 1/3) |
| Simulated scans | 59 / 112 |
| ↳ is struck | 24 / 55 (18 phrases never read by Tesseract) |
| ↳ is underlined | 20 / 37 |
| ↳ is not struck / is not underlined | 7 / 8, 8 / 12 |

The simulated scans have 3 fewer "is underlined" checks than the text-layer count of 40, because those 3 are on the real scans. Most strike misses happen because Tesseract never reads the struck text. Where it does, about two thirds of strikes are caught. shrike keeps low-confidence Tesseract words that lie on a detected stroke, since struck words are often read with low confidence (`SHRIKE_STROKE_CONF`, default 0; `off` restores the 0.1 behaviour).

**With a parser's own words.** The same pages were saved as image-only PDFs (`eval/make_scan_pdfs.py`) and read by LiteParse 2.23 with two OCR backends. Their boxes replaced shrike's OCR (`eval/eval_scan_words.py`), which is what a user of that parser would get.

| Words on simulated scans (test half) | All checks | Is struck | Is underlined |
|---|---|---|---|
| shrike's own Tesseract (default) | 57 / 112 | 22 / 55 (21 never read) | 19 / 37 |
| LiteParse + Tesseract, word boxes | 39 / 112 | 3 / 55 (36 never read) | 20 / 37 |
| LiteParse + OCRia-nano, line boxes | **75 / 112** | **36 / 55** (none missing) | **20 / 37** |

These image-only PDFs re-encode each page once more as JPEG, so the first row differs slightly from the table above (57 against 59).

## ParseBench-1

The first [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench) has `is_strikeout` and `is_underline` checks on 122 documents from its text section. Its PDFs are the same files as ParseBench-2's text collection, but none of them is a ParseBench-2 strikeout or underline page. They include scans, Japanese text, tracked changes and broken text layers. The checks are positive only, so they measure recall: a check passes when the text appears marked anywhere on the page. ParseBench-1 counts hyperlink underlines as underlines, while ParseBench-2 and shrike do not. Those 88 checks are left out below; shrike passes 6 of them.

| ParseBench-1 checks | 0.1 first run | 0.1 release | 0.2 |
|---|---|---|---|
| Strikeout | 17 / 44 | 32 / 44 | 31 / 44 |
| Underline | 158 / 317 | 182 / 317 | 185 / 317 |
| ↳ text-layer documents | | 31/36, 130/160 | 31/36, 131/160 |
| ↳ documents with scanned regions | | 1/8, 52/157 | 0/8, 54/157 |

The first run exposed three general problems, fixed before 0.1: pages with a scan under a little digital text were read from the text layer, PDFs with broken font encodings were read as garbage, and marks inside joined words (`103101`) were missed. The fixes were checked on ParseBench-2's dev half, so the later columns are not an unseen result.

On the 52 documents with scanned regions, underline checks passed 54/157 with shrike's own OCR, 57/157 with OCRia-nano's words and 60/157 with LiteParse + Tesseract's. OCRia-nano leaves far fewer checks unread (12 against 34), but the extra text it reads is on the hardest images, where the lines are also hard to see.

## Speed

On one core of an Intel i7-10700K, 233 born-digital ParseBench-2 pages took 48 ms each. Pages with scanned regions take about 2.5 s, mostly Tesseract. Pages are independent, so run one process per core for throughput.

## Disclosures

- **Training data.** All synthetic. No ParseBench page and no bill page was used in training.
- **Prior exposure.** Before the dev/test split was fixed, about 60 ParseBench-2 pages from these collections were looked at to choose the vertical bands for strike and underline positions.
- **Selection.** The ParseBench-2 dev half, and from 0.2 the Texas bills, were used to choose among models and line filters.
- **Test half scored more than once.** For 0.1 the test half was scored for a first release candidate, again after the ParseBench-1 fixes, and for the final models. The second scoring showed that the first version of the word-splitting rule cut words in headings. That rule was then tightened using a count of splits over all ParseBench-2 pages, not test scores. A model trained with extra parser-style scan rows was also scored, rejected on dev, and its test numbers printed alongside. For 0.2, the bundled model was chosen on dev and scored once on the test half. Its test errors were then examined, and two fixes for the financial-table errors were tried (monotone constraints on how far a line extends past the text). Both lowered dev underline from 95.3 to 94.7 and were rejected, so the test half was not scored again.
- **Missing text.** A check whose text cannot be found in the words read counts as a failure.

## Reproducing

You need a parse-bench checkout with ParseBench-2 downloaded (set `PB2_DATA` and `PARSEBENCH_DIR`) and a parser's saved results.

```bash
python3 eval/pb2_spans.py spans.json --model shrike/models/shrike.json
python3 eval/remark_saved.py indra spans.json runs/indra       # re-mark and re-score saved results (--keep_marks to add only)
python3 eval/split_scores.py runs/indra indra_shrike       # dev / test split, word P / R
python3 eval/bootstrap_ci.py runs/indra indra_shrike       # 95% intervals
python3 eval/eval_pb2.py --model shrike/models/shrike.json --split test     # rule level
python3 eval/eval_scans.py --model shrike/models/shrike.json --split test   # scans
python3 eval/eval_pb1.py --rules text_formatting.jsonl --per_doc                    # ParseBench-1
python3 eval/make_scan_pdfs.py scans/                                               # image-only scan PDFs
python3 eval/eval_scan_words.py --pdf_dir scans/ --words_dir lit_json/ --split test   # scans with a parser's words
python3 eval/eval_bills.py --bills wa2526/                                           # Washington or Texas bills
```

For the Washington bills (`eval/wa2526_bills.txt`), `HB1005` is `https://lawfilesext.leg.wa.gov/biennium/2025-26/{Htm,Pdf}/Bills/House%20Bills/1005.{htm,pdf}` (`Senate%20Bills` for `SB`); save them as `HB1005.htm` and `HB1005.pdf` in one folder. For Texas (`eval/tx89_bills.txt`) the files are at `https://capitol.texas.gov/tlodocs/89R/billtext/{html,pdf}/BILL.{htm,pdf}`. Please fetch slowly. `eval_bills.py --markdown_dir` scores another tool's per-page Markdown the same way.

`text_formatting.jsonl` is in the [ParseBench](https://huggingface.co/datasets/llamaindex/ParseBench) dataset. If a parser's pipeline is registered by your own module (for example a pinned variant), list it in `PARSEBENCH_EXTRA_IMPORTS` for `remark_saved.py`.

For Docling, parse-bench's `docling_parse` pipeline needs an HTTP endpoint. `eval/docling_serve.py PORT` is a local one: run it with Docling installed, then set `DOCLING_PARSE_ENDPOINT_URL=http://127.0.0.1:PORT`. Likewise, `eval/unstructured_serve.py PORT [WORKERS]` stands in for the Unstructured API: set `UNSTRUCTURED_API_URL=http://127.0.0.1:PORT` and any `UNSTRUCTURED_API_KEY`. Marker runs locally through `marker_fast` with `MARKER_PYTHON` pointing at a Python that has `marker-pdf`.
