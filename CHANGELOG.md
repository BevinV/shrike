# Changelog

## 0.2.0 (2026-12-11)

- One call for any parser: `shrike.mark(pdf, output)` takes a Markdown or HTML string, Docling, PyMuPDF4LLM, MarkItDown, Unstructured, LangChain or LlamaIndex output and returns it marked; `shrike.wrap(parser)` makes a drop-in replacement; `shrike parse FILE.pdf --with docling|pymupdf4llm|markitdown` runs the parser and marks it from the command line. Recipes in docs/INTEGRATIONS.md.
- A demo notebook for Google Colab (`notebooks/demo.ipynb`) with a sample bill (`examples/`).
- Parser marks are now replaced by default. Parsers that write their own strike and underline marks are often wrong, so shrike removes them (keeping underlines around links) and writes its own. `--keep_marks` / `replace=False` restores the 0.1 behaviour of only adding marks.
- Text that is both struck and underlined gets both marks, properly nested, in Markdown and HTML.
- Fewer false underlines from lines that are not marks: leader lines from tracked changes to comment balloons are dropped, table rules drawn cell by cell are joined into one line, and white lines are kept only under light text.
- Scans: low-confidence OCR words that lie on a detected stroke are kept, since struck words are often read with low confidence (`SHRIKE_STROKE_CONF`).
- New model trained with three more synthetic page sets (financial statements, double marks, legislation-style pages). A bug in the training-page generator that misplaced JavaScript-drawn lines was fixed; models built from different random draws now agree to within 0.3 points.
- A clear error for page numbers beyond the end of the document.
- New fresh test on 60 Washington State bills (word-level F1 1.000 / 1.000). The Texas bills became a development set.

## 0.1.0 (2026-12-10, not published, under the name strikeline)

- First version: born-digital and scanned PDFs, Markdown / HTML / element marking, parser words on scans, 41 features and two LightGBM ensembles in JSON.
