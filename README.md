# shrike

[![tests](https://github.com/BevinV/shrike/actions/workflows/tests.yml/badge.svg)](https://github.com/BevinV/shrike/actions/workflows/tests.yml)
[![licence: Apache-2.0](https://img.shields.io/badge/licence-Apache--2.0-blue.svg)](LICENSE)
![python 3.9-3.14](https://img.shields.io/badge/python-3.9--3.14-blue.svg)
[![model on Hugging Face](https://img.shields.io/badge/%F0%9F%A4%97-model-yellow.svg)](https://huggingface.co/greasebird/shrike)
[![Open in Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/BevinV/shrike/blob/main/notebooks/demo.ipynb)

Put strikethrough and underline back into any PDF parser's Markdown. One 820 KB model file that runs on a CPU, with no GPU and no ML framework.

Most PDF-to-Markdown tools drop strikethrough and underline. In a redlined contract or a bill, a deleted clause then reads as if it were still in force. shrike reads the PDF itself, finds the marked words, and writes `~~struck~~` and `<u>underlined</u>` into the Markdown or HTML your parser already produced. It leaves the parser's text alone.

![A Washington bill page, the plain Markdown a parser produces, and the same Markdown after shrike](docs/example.png)

**Try it without installing anything:** [open the demo in Google Colab](https://colab.research.google.com/github/BevinV/shrike/blob/main/notebooks/demo.ipynb). It runs on a sample bill, or you can upload your own PDF.

## Results at a glance

On the strikeout and underline cases of [ParseBench-2](https://huggingface.co/datasets/llamaindex/ParseBench-2), parsers that drop formatting go from about 13 to 77–92 on strikeout and from 23 to 87–90 on underline. These are held-out cases, scored with the benchmark's own metric:

| Parser (test cases, 95% CI in brackets) | Strikeout | Underline |
|---|---|---|
| Docling 2.157 | 12.7 → **90.7** (85–95) | 23.1 → **88.1** (80–95) |
| OpenDataLoader PDF 2.5.25 | 12.7 → **92.1** (87–96) | 23.1 → **86.8** (78–94) |
| MarkItDown 0.1.10 | 12.7 → **87.9** (81–94) | 23.1 → **89.5** (81–96) |
| Unstructured 0.27.39, fast | 12.7 → **84.5** (77–91) | 23.1 → **89.4** (81–96) |
| Indra OCR 1.2.0 | 12.1 → **91.1** (87–95) | 23.1 → **87.5** (79–95) |
| Marker 2.2.1, fast mode | 12.1 → **88.3** (82–93) | 22.6 → **86.7** (79–94) |
| Unstructured 0.27.39, hi_res | 12.7 → **76.9** (68–86) | 23.1 → **88.3** (80–96) |
| PyMuPDF4LLM 2.2 | 81.4 → **91.7** (87–96) | 74.0 → **86.0** (78–93) |
| LiteParse 2.23 + Tesseract | 74.0 → **90.6** (85–95) | 61.6 → **89.0** (82–95) |
| LiteParse 2.23 + OCRia-nano 1.5.0 | 84.2 → **91.1** (86–96) | 54.8 → **89.9** (83–96) |

The test half is 63 strikeout and 52 underline documents; the intervals come from resampling them. The other half was used for tuning, and there underline scores are higher (95.3 with Indra against 87.5 here). Much of that gap comes from large financial tables, where a row border sits right under a row of figures: four such documents hold 624 of the 628 wrongly marked underline words.

For context, the [ParseBench-2 paper](https://arxiv.org/abs/2611.17400) (Table 21) reports these two subsets for commercial parsers: LlamaParse Agentic Plus 94.5 / 92.4, Reducto r-1 95.5 / 94.6, Datalab Balanced 91.0 / 92.8, Mistral OCR 4.1 25.3 / 20.0. Those were scored on an earlier dataset version over all cases, so they are not directly comparable. Over all cases, the ten parsers above with shrike score 88–92 on strikeout and 90–93 on underline, except Unstructured hi_res (78.5 / 88.7).

On real redlines it is close to perfect. The fresh test was 332 pages from 60 randomly drawn 2025-26 Washington State bills, labelled from the legislature's own HTML and used only once, for the final scoring. The bills have 5,304 struck and 7,724 underlined words; shrike's recall is 1.000 and 0.999, and its precision 1.000 on both:

| Word-level F1, Washington bills | Strikeout | Underline |
|---|---|---|
| **shrike** | **1.000** | **1.000** |
| LiteParse 2.23, its own marks | 0.826 | 0.782 |
| PyMuPDF4LLM 2.2, its own marks | 0.411 | 0.408 |

The scores count the 96.5% of labelled words that could be matched to the PDF's words.

Scans work, but are much harder: on simulated scans of the test pages, 59 of 112 benchmark checks pass, against 109 of 115 on the born-digital test pages. Born-digital pages take about 50 ms each on one CPU core.

The protocol, all tables, scans, ParseBench-1, the disclosures and how to reproduce everything are in [docs/EVALUATION.md](docs/EVALUATION.md).

## Install

```bash
pip install git+https://github.com/BevinV/shrike                     # born-digital PDFs
pip install "shrike-pdf[scan] @ git+https://github.com/BevinV/shrike" # + scans and images
```

The pip package is named `shrike-pdf` (plain `shrike` is taken on PyPI); you import and run `shrike`. Scans also need Tesseract on the path (e.g. `apt install tesseract-ocr`). The model file ships inside the package; the [Hugging Face copy](https://huggingface.co/greasebird/shrike) is the same file.

## Use

Add one line after your parser. `shrike.mark` takes the PDF and whatever your parser returned, and gives the same thing back with the marks added:

```python
import shrike

md = shrike.mark("contract.pdf", md)          # your parser's Markdown or HTML string
```

It recognises the output of common tools directly:

| Your parser gives you | Pass it as it is | You get back |
|---|---|---|
| Markdown or HTML (any parser: Marker, LlamaParse, OpenDataLoader, ...) | the string | the marked string |
| Docling | `converter.convert(pdf)` or its `.document` | marked Markdown |
| PyMuPDF4LLM | `to_markdown(pdf)` or `to_markdown(pdf, page_chunks=True)` | the same, marked |
| MarkItDown | `MarkItDown().convert(pdf)` | marked Markdown |
| Unstructured | the element list from `partition_pdf(pdf)` | copies of the elements, each marked inside its own box |
| LangChain / LlamaIndex | a list of `Document`s or nodes | copies, marked page by page |
| one string per page | the list | the list, marked page by page |

Or wrap the parser once and use it as before:

```python
import pymupdf4llm, shrike

to_markdown = shrike.wrap(pymupdf4llm.to_markdown)
md = to_markdown("contract.pdf")
```

From the command line, with no code:

```bash
shrike parse contract.pdf --with docling -o marked.md    # runs the parser for you: docling, pymupdf4llm or markitdown
shrike mark contract.pdf parsed.md -o marked.md          # or mark output you already have (.html files get <s> / <u>)
shrike detect contract.pdf                               # just list the marked spans
```

[docs/INTEGRATIONS.md](docs/INTEGRATIONS.md) has a tested recipe for each parser.

`shrike detect` on the bill above prints:

```
p1	strike	text	(eighteen)
p1	strike	text	(children, youth, and families . The department of)
p1	strike	text	(shall)
p1	underline	text	18,
p1	underline	text	to
p1	underline	text	If the earned release date is prior to the person' s 21st
```

For more control, the lower-level calls are:

```python
spans = shrike.detect("contract.pdf")       # [{"page", "kind", "text", "bbox", "words", "source", ...}]
marked = shrike.mark_markdown(parser_markdown, spans)
marked = shrike.mark_html(parser_html, spans)                 # <s> / <u>, kept well nested around inline tags
cells = shrike.mark_elements(parser_elements, spans)          # elements with boxes: {"page", "bbox", "text"}
```

`detect --json` gives boxes for every span and word (PDF points, top-left origin), and `detect` also reads images (PNG, JPEG, TIFF incl. multi-page) as scans.

How the lower-level calls fit together:
- Markdown or HTML: `mark_markdown` and `mark_html` find each marked phrase in the text, using the words around it to pick the right occurrence.
- Elements with boxes, such as JSON with paragraphs or table cells: `mark_elements` gives each element only the marked words inside its box. A struck table row is then marked cell by cell, and a phrase that occurs in several cells is marked only where it is struck. Boxes can be in points, pixels or 0–1 page coordinates (`unit=`), measured from the top or bottom (`origin=`).
- Your own processing: `detect` returns every span with its words and boxes, ready for JSON, overlays or search.

On scans, you can use your parser's own words if it has good OCR. shrike runs Tesseract on scanned regions only to learn where the words are. If your parser gives text with boxes, pass those instead: that avoids a second OCR, and the marked text is exactly your parser's text.

```bash
lit parse scan.pdf --format json > words.json          # e.g. LiteParse with OCRia-nano
shrike mark scan.pdf parsed.md --words words.json -o marked.md
```

```python
import json
words = shrike.words.from_liteparse(json.load(open("words.json")))
# or any OCR: shrike.words.from_items([{"page": 0, "text": "...", "bbox": [x0, y0, x1, y1]}, ...],
#                                         unit="pt" | "px" (with dpi=) | "norm" (with page_sizes=))
spans = shrike.detect("scan.pdf", words=words)
```

Items can be single words or whole lines; lines are split into words at the gaps in the ink. The words are used only inside scanned regions, since pages with a usable text layer are always read from the PDF. This helps only when the parser reads struck text well. An OCR that reads straight through strike lines loses most struck words: on simulated scans, LiteParse + Tesseract leaves 36 of 55 struck phrases unread and shrike's own OCR 21, which is why shrike paints the lines out before reading.

How the marking behaves:
- Words are matched while ignoring spacing, punctuation, hyphenation, inline markup and HTML tags, and a few OCR letter errors on scanned pages.
- The parser's own strike and underline marks are replaced by shrike's, except underlines around links. Parsers that mark formatting themselves are often wrong (see the evaluation). Pass `--keep_marks` (`replace=False`) to keep them and only add missing marks.
- Text that is both struck and underlined, such as an insertion that was later deleted, gets both marks, nested: `<u>new ~~and deleted~~</u>`.
- Inside HTML tables, Markdown mode writes `<s>` instead of `~~`.
- A mark stays on its own part of a joined word (`105~~103~~`).

## How it works

1. **Read the page.** Each part of a page is read in one of two ways.
   - From the text layer: words come from the PDF (pypdfium2), and candidate lines are the thin horizontal paths and rectangles in its drawing.
   - By OCR, for a page with no usable text layer (none at all, or a broken font encoding that reads like `&>66*;B 8?.;7`), and for any large image with almost no PDF text over it, such as a scanned insert. The region is rendered at 200 dpi and long thin horizontal strokes are found with a morphological opening. If there are none, OCR is skipped. Otherwise the strokes are painted out, keeping letter stems that cross them, and Tesseract reads the words.
   - Lines that are not marks are removed or repaired first: the leader lines that join Word's tracked changes to comment balloons, table rules drawn cell by cell (joined into one line, so they no longer look like an underline of each cell) and white lines over dark text.
   - Where one mark ends and a different one begins inside a word, as in tracked page numbers `103101` with `103` underlined and `101` struck, the word is split there.
2. **Describe each word.** The lines that overlap a word are sorted by height into a strike position (near the middle of the text) and an underline position (near the bottom). 41 features describe them and the word: position, thickness and coverage of the line, whether it runs past the text or into a column edge, parallel lines nearby (which signal table grids and boxes), colour, links and dashes.
3. **Classify.** Two small LightGBM ensembles (200 trees each), stored as JSON and evaluated in plain Python, decide strike and underline per word.

The hard part is the look-alikes: hyperlink underlines, table rules and cell borders, headings sitting on a rule, form fill-in lines, box edges and the connector lines of tracked-change balloons.

## Training data

All training data is synthetic. `training/gen_chrome.py` writes random one-page documents as HTML and prints them to PDF with headless Chrome. They include paragraphs with struck and underlined spans in redline colours and the text colour, links, headings, tables of several styles with struck rows, forms with fill-in lines, running headers, Word-style tracked changes, financial statements with sub-total and total rules, spans with both marks, and legislation-style pages. The answer for each line is hidden in the lowest bits of its colour and removed before any feature is computed. Words come from the public-domain Moby word list.

The bundled model was built from scratch by:

```bash
pip install -e ".[scan,train]" && playwright install chromium
training/build_model.sh shrike/models/shrike.json
```

It renders 13,500 pages: 9,000 general ones and 1,500 each of financial statements, double marks and legislation. Training uses 12,150 of them; the rest are held out for a synthetic validation report. It also makes scan-like versions of 2,500 general pages. The build takes about 1.5 hours on 8 cores. No benchmark or bill page was used in training.

## Limitations

- Large financial tables whose row borders sit directly under the figures can get whole rows marked as underlined.
- Scans: results depend on Tesseract, and struck text it cannot read cannot be marked. Set `--lang` for non-English pages (e.g. `eng+deu`). Inside scanned regions there is no link information, so underlined links there are reported as underlines.
- Lines must be roughly horizontal: wavy underlines, diagonal strikes and hand-drawn marks are not handled.
- Double underlines are not told apart from single ones. Highlight, bold and colour changes on their own are not detected.
- A mark covering only part of a word is found only where a different mark covers the rest (`103101`).
- "Underline" follows ParseBench-2's convention: link underlines do not count.
- The evaluation is mostly English. The born-digital path is language-independent but has only been measured on ParseBench-2.

## More

- [docs/EVALUATION.md](docs/EVALUATION.md): protocol, every table, disclosures and how to reproduce them.
- [CHANGELOG.md](CHANGELOG.md): what changed in each release.
- [CITATION.cff](CITATION.cff): how to cite.

## Licence

Apache-2.0 for the code and the model. Runtime dependencies are all permissive: pypdfium2 (Apache-2.0 / BSD-3), and with `[scan]` OpenCV, pytesseract and Tesseract (Apache-2.0). The bundled word lists come from the Moby project and are in the public domain.
