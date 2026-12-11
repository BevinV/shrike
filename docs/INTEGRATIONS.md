# Using shrike with your parser

shrike runs after your parser. It reads the same PDF, finds the struck and underlined words, and adds `~~struck~~` and `<u>underlined</u>` to what the parser produced. Your parser's text is not changed.

To try it first without installing anything, use the [Colab demo](https://colab.research.google.com/github/BevinV/shrike/blob/main/notebooks/demo.ipynb).

Each recipe below was run on a Washington State bill with the version shown. The marks come out the same whichever parser produced the text.

## Docling (tested with 2.68)

```python
from docling.document_converter import DocumentConverter
import shrike

result = DocumentConverter().convert("contract.pdf")
md = shrike.mark("contract.pdf", result)            # marked Markdown
```

Command line: `shrike parse contract.pdf --with docling -o marked.md`

## PyMuPDF4LLM (tested with 2.2)

```python
import pymupdf4llm, shrike

md = shrike.mark("contract.pdf", pymupdf4llm.to_markdown("contract.pdf"))

# page chunks keep their structure; each page is marked with its own page's marks
chunks = shrike.mark("contract.pdf", pymupdf4llm.to_markdown("contract.pdf", page_chunks=True))

# or wrap it once
to_markdown = shrike.wrap(pymupdf4llm.to_markdown)
md = to_markdown("contract.pdf")
```

PyMuPDF4LLM writes some strike and underline marks of its own. shrike replaces them with its own by default, because theirs are often wrong. Pass `replace=False` to keep them and only add missing ones.

Command line: `shrike parse contract.pdf --with pymupdf4llm -o marked.md`

## MarkItDown (tested with 0.1.10)

```python
from markitdown import MarkItDown
import shrike

md = shrike.mark("contract.pdf", MarkItDown().convert("contract.pdf"))
```

Command line: `shrike parse contract.pdf --with markitdown -o marked.md`

## Marker (tested with 2.2.1)

Marker writes a Markdown file, so mark that file:

```bash
marker_single contract.pdf --output_dir out
shrike mark contract.pdf out/contract/contract.md -o marked.md
```

Or in Python, pass the Markdown string: `shrike.mark("contract.pdf", markdown)`.

## Unstructured (tested with 0.27.39)

```python
from unstructured.partition.pdf import partition_pdf
import shrike

elements = partition_pdf("contract.pdf")
elements = shrike.mark("contract.pdf", elements)     # copies of the elements, text marked
```

Each element gets only the marked words inside its own box, so a struck table row is marked cell by cell. Both the fast and hi_res strategies work, because the element coordinates are read in whatever space Unstructured reports them.

## LangChain (tested with langchain-community 0.3.13)

```python
from langchain_community.document_loaders import PyPDFLoader
import shrike

docs = PyPDFLoader("contract.pdf").load()
docs = shrike.mark("contract.pdf", docs)             # copies, page_content marked page by page
```

Any list of `Document`s works. When `metadata["page"]` (0-based) or `metadata["page_number"]` (1-based) is set, each document is marked with its own page's marks only; otherwise with the whole PDF's.

## LlamaIndex (tested with llama-index-core 0.12.8)

```python
from llama_index.core import SimpleDirectoryReader
import shrike

docs = SimpleDirectoryReader(input_files=["contract.pdf"]).load_data()
docs = shrike.mark("contract.pdf", docs)             # copies, text marked page by page (page_label)
```

## Any other parser

- **A Markdown or HTML string:** `shrike.mark(pdf, text)`, or on the command line `shrike mark contract.pdf parsed.md -o marked.md`. HTML is recognised automatically and gets `<s>` / `<u>` tags.
- **One string per page:** `shrike.mark(pdf, pages)` marks each page with its own marks.
- **Elements with boxes** (paragraphs, table cells): pass dicts with `page` (0-based), `bbox` and `text`. Add `unit="px", dpi=...` or `unit="norm"` if the boxes are not in PDF points, and `origin="bottom"` if y grows upwards.
- **Your own processing:** `shrike.detect(pdf)` returns every span with its text, page and word boxes.

## Scanned pages

shrike reads scanned pages with Tesseract (install it, and `pip install "shrike-pdf[scan] @ git+https://github.com/BevinV/shrike"`). If your parser has better OCR, give shrike its words with boxes, so there is no second OCR and the marked text is exactly your parser's text:

```python
words = shrike.words.from_items(parser_words, unit="px", dpi=200)   # [{"page", "text", "bbox"}, ...]
md = shrike.mark("scan.pdf", md, words=words)
```

## Speed and cost

About 50 ms per born-digital page on one CPU core, with no GPU and no network. Scanned pages take about 2.5 s, mostly Tesseract. If you already called `shrike.detect`, pass `spans=` to `shrike.mark` so the PDF is not read twice.
