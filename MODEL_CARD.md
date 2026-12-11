---
license: apache-2.0
library_name: shrike
pipeline_tag: tabular-classification
language:
  - en
datasets:
  - llamaindex/ParseBench-2
metrics:
  - f1
tags:
  - pdf
  - document-parsing
  - strikethrough
  - underline
  - redline
  - markdown
  - lightgbm
  - cpu
  - tiny
model-index:
  - name: shrike-0.2.0
    results:
      - task:
          type: tabular-classification
          name: Strikethrough and underline detection
        dataset:
          type: washington-bills-2025-26
          name: Washington State bills 2025-26 (60 bills, 332 pages)
          split: test
        metrics:
          - type: f1
            name: Strikeout word F1
            value: 1.000
          - type: f1
            name: Underline word F1
            value: 1.000
        source:
          name: shrike evaluation
          url: https://github.com/BevinV/shrike/blob/main/docs/EVALUATION.md
      - task:
          type: tabular-classification
          name: Strikethrough and underline detection
        dataset:
          type: llamaindex/ParseBench-2
          name: ParseBench-2 strikeout and underline (test half, Indra OCR 1.2.0 + shrike)
          split: test
        metrics:
          - type: formatting_v2
            name: Strikeout score
            value: 91.1
          - type: formatting_v2
            name: Underline score
            value: 87.5
        source:
          name: shrike evaluation
          url: https://github.com/BevinV/shrike/blob/main/docs/EVALUATION.md
---

# shrike

Put strikethrough and underline back into any PDF parser's Markdown. This is the model behind the [shrike](https://github.com/BevinV/shrike) package: two small gradient-boosted tree ensembles, 820 KB of JSON, that decide for each word on a PDF page whether it is struck through and whether it is underlined. It runs on a CPU in plain Python, at about 50 ms per born-digital page.

![A Washington bill page, the plain Markdown a parser produces, and the same Markdown after shrike](https://huggingface.co/greasebird/shrike/resolve/main/example.png)

**Try it:** [demo notebook in Google Colab](https://colab.research.google.com/github/BevinV/shrike/blob/main/notebooks/demo.ipynb). Nothing to install.

## Use

The model file ships inside the package, so there is nothing to download separately.

```bash
pip install git+https://github.com/BevinV/shrike                     # born-digital PDFs
pip install "shrike-pdf[scan] @ git+https://github.com/BevinV/shrike" # + scans and images (needs Tesseract)

shrike parse contract.pdf --with docling -o marked.md   # run a parser and add the marks
shrike mark contract.pdf parsed.md -o marked.md        # or mark output you already have
shrike detect contract.pdf --json                      # spans with words and boxes
```

```python
import shrike
md = shrike.mark("contract.pdf", md)   # your parser's Markdown/HTML, or Docling, PyMuPDF4LLM, MarkItDown,
                                       # Unstructured, LangChain or LlamaIndex output as it is
```

Recipes for each parser: [docs/INTEGRATIONS.md](https://github.com/BevinV/shrike/blob/main/docs/INTEGRATIONS.md).

The pip package is named `shrike-pdf`; you import and run `shrike`. To use a downloaded copy of the model file explicitly: `shrike.detect("contract.pdf", model=shrike.load_model("shrike.json"))`.

## Results

**Real legislative redlines, a fresh test.** 332 pages of 60 randomly drawn 2025-26 Washington State bills, labelled from the legislature's HTML and scored once. shrike's word-level F1 is **1.000** for strikeout (5,304 words) and **1.000** for underline (7,724 words). On the same pages, LiteParse's own marks score 0.826 / 0.782 and PyMuPDF4LLM's 0.411 / 0.408.

**[ParseBench-2](https://huggingface.co/datasets/llamaindex/ParseBench-2)**, held-out (even-numbered) cases, the benchmark's own score, each parser's output before → after shrike, with 95% bootstrap intervals:

| Parser | Strikeout | Underline |
|---|---|---|
| Docling 2.157 | 12.7 → 90.7 (85–95) | 23.1 → 88.1 (80–95) |
| OpenDataLoader PDF 2.5.25 | 12.7 → 92.1 (87–96) | 23.1 → 86.8 (78–94) |
| MarkItDown 0.1.10 | 12.7 → 87.9 (81–94) | 23.1 → 89.5 (81–96) |
| Unstructured 0.27.39 (fast) | 12.7 → 84.5 (77–91) | 23.1 → 89.4 (81–96) |
| Indra OCR 1.2.0 | 12.1 → 91.1 (87–95) | 23.1 → 87.5 (79–95) |
| Marker 2.2.1 (fast) | 12.1 → 88.3 (82–93) | 22.6 → 86.7 (79–94) |
| Unstructured 0.27.39 (hi_res) | 12.7 → 76.9 (68–86) | 23.1 → 88.3 (80–96) |
| PyMuPDF4LLM 2.2 | 81.4 → 91.7 (87–96) | 74.0 → 86.0 (78–93) |
| LiteParse 2.23 + Tesseract | 74.0 → 90.6 (85–95) | 61.6 → 89.0 (82–95) |
| LiteParse 2.23 + OCRia-nano 1.5.0 | 84.2 → 91.1 (86–96) | 54.8 → 89.9 (83–96) |

The parsers' text is not changed: text scores move by +0.3 to +0.8. For the last three rows, shrike replaces the parser's own marks, which is the default; `--keep_marks` only adds marks.

The odd-numbered cases were used for tuning, and their underline scores are higher (95.3 with Indra against 87.5). Most of the wrongly marked underline words on the test half are in four financial-statement documents, where row borders sit directly under the figures.

**Scans** are much harder. On simulated scans of the test pages, 59 of 112 checks pass with the built-in Tesseract, and 75 of 112 when a parser's own OCR words (LiteParse + OCRia-nano) are passed in. Born-digital test pages pass 109 of 115.

**Stability.** Models built by the same recipe from different random draws score within 0.3 points of each other.

The full protocol, all tables, ParseBench-1 and the disclosures are in [docs/EVALUATION.md](https://github.com/BevinV/shrike/blob/main/docs/EVALUATION.md).

## Model

- 200 trees per task, 15 leaves each, stored as JSON and evaluated in plain Python. No ML framework is needed at run time.
- Inputs: 41 features of a word and of the horizontal lines overlapping it, from the PDF's text layer and vector drawing, or from the page image plus Tesseract for scans.
- Outputs: a strike flag and an underline flag per word.

## Training

The model was trained on synthetic data only. Headless Chrome rendered 13,500 one-page documents from random HTML, and 12,150 of them were used for training; the rest were held out for validation. Scan-like versions of 2,500 pages were added. The pages include struck and underlined spans (some with both marks), links, headings with look-alike rules, tables, financial statements with sub-total and total rules, forms, Word-style tracked changes and legislation-style pages. Labels come from the generator. No ParseBench page and no bill page was used for training. The recipe is `training/build_model.sh` in the repository.

## Intended use and limits

Use it to restore deletions and underlines that PDF parsers lose, for example in redlined contracts, legislation and tracked-change exports.

It does not handle wavy, diagonal or hand-drawn marks, highlights, or telling double underlines from single ones. Large financial tables can get whole rows marked as underlined. Link underlines are deliberately not reported. On scans, accuracy is bounded by the OCR.

## Citation

```bibtex
@software{shrike,
  title   = {shrike: strikethrough and underline detection for PDF parsers},
  author  = {V, Bevin},
  year    = {2026},
  version = {0.2.0},
  url     = {https://github.com/BevinV/shrike}
}
```

## Licence

Apache-2.0.
